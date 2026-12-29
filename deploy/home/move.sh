#!/usr/bin/env bash
# Moves everything off the VPS onto the owner's Linux machine (docs/HOSTING.md, "Moving off the VPS").
# Run it on that machine, as your normal user, from a clone of this repo. It asks for the SSH key's
# passphrase once and for sudo where root is needed. In this order:
#
#   move.sh look        what is on the VPS, and is this machine ready (changes nothing)
#   move.sh copy        copy the VPS's whole disk here and check it (nothing stops)
#   move.sh install     set Front Desk up here (starts nothing)
#   move.sh switch      stop the bot on the VPS, bring its data here, start it here
#   move.sh check       is the bot healthy here, and stopped there
#   move.sh back        undo the switch: stop it here, send its data back, start it on the VPS
#   move.sh last-copy   stop everything on the VPS, Minecraft too, copy it again and compare every file
#   move.sh minecraft   start Monkey SMP here, from that last copy
#   move.sh players     connect the server to playit.gg, so players reach it without this house's address
#
# When the VPS is gone and nothing was copied, instead of all of the above but check and players:
#
#   move.sh rebuild            set the bot up here from its newest off-site backup and a new Discord token
#   move.sh rebuild-minecraft  set Monkey SMP up here from its newest backup in Cloudflare R2
#
# Two bots must never share one token, so nothing starts on one machine until the other has none.
# Copies go to ~/vps-copy (mode 700): they hold passwords, tokens and member data. No secret is printed.
#
#   VPS=monkey      the SSH name of the VPS, or root@ADDRESS
#   KEEP=DIR        where the copies go
set -euo pipefail

VPS=${VPS:-monkey}
KEEP=${KEEP:-$HOME/vps-copy}
WAIT_HEALTHY=${WAIT_HEALTHY:-420}   # seconds; the first health check comes after about a minute
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$(cd "$HERE/../.." && pwd)
REPO=/srv/front-desk/repo
MINECRAFT=/srv/monkey/MonkeySMP-Server
umask 077

say() { printf '\n== %s\n' "$*"; }
die() { printf '\nSTOPPED: %s\n' "$*" >&2; exit 1; }
confirm() {
    local answer=''
    read -r -p "$1 Type yes to go on: " answer || true
    [ "$answer" = yes ] || die 'nothing was changed.'
}

# ---------------------------------------------------------------- the VPS, as root over one SSH connection
sock=$(mktemp -d)
SSH=(ssh -o ControlMaster=auto -o "ControlPath=$sock/s" -o ControlPersist=yes -o ServerAliveInterval=30)
SUDO=''
hang_up() { "${SSH[@]}" -O exit "$VPS" 2>/dev/null || true; rm -rf "$sock"; }
trap hang_up EXIT

quoted() { printf "'%s'" "${1//\'/\'\\\'\'}"; }
# "remote SCRIPT": runs SCRIPT with sh as root on the VPS. "remote_in" is the same with our stdin.
remote_in() { "${SSH[@]}" "$VPS" "${SUDO}sh -c $(quoted "$1")"; }
remote() { remote_in "$1" </dev/null; }
connect() {
    "${SSH[@]}" "$VPS" true </dev/null ||
        die "can't sign in to the VPS as '$VPS'. Run 'ssh $VPS' to see why, or use VPS=root@ADDRESS."
    [ "$("${SSH[@]}" "$VPS" id -u </dev/null)" = 0 ] || SUDO='sudo -n '
    [ "$(remote 'id -u')" = 0 ] || die "$VPS has no root access without a password. Use VPS=root@ADDRESS."
    remote "[ -d $REPO ]" || die "$VPS has no $REPO, so it isn't the machine the bot runs on."
}

# ---------------------------------------------------------------- shared pieces
# The one-off container both machines use for the database: it runs as the bot's user, so root never
# opens a file in bot/data. "< /dev/null" keeps it off the caller's stdin.
PACK="cd $REPO && docker compose run --rm --no-deps -T bot sh -c 'python /app/server/migrate_host.py pack --apply --out /tmp/m >&2 && cat /tmp/m/*.tar.gz' < /dev/null"
UNPACK="cd $REPO && docker compose run --rm --no-deps -T bot sh -c 'cat > /tmp/m.tar.gz && python /app/server/migrate_host.py unpack /tmp/m.tar.gz --apply --force'"
RUNNING='docker ps -q --filter name=^front-desk$'
STATE='docker inspect -f "{{.State.Health.Status}}" front-desk 2>/dev/null || echo missing'
STOP="cd $REPO && systemctl disable --now \$(cd /etc/systemd/system && ls front-desk-*.timer) 2>/dev/null
systemctl stop 'front-desk-*.service'
docker compose down
[ -z \"\$($RUNNING)\" ]"

here() { sudo sh -c "$1"; }

# "db_ok FILE": the archive opens, matches its checksum and passes SQLite's integrity check.
db_ok() { python3 "$SRC/server/migrate_host.py" unpack "$1" >"$1.log" && grep '^Archive OK' "$1.log"; }

# "wait_healthy here|remote": Docker calls the bot healthy once its heartbeat is fresh.
wait_healthy() {
    local waited=0 state=''
    while [ "$waited" -lt "$WAIT_HEALTHY" ]; do
        state=$("$1" "$STATE")
        if [ "$state" = healthy ]; then echo "The bot is healthy after ${waited}s."; return 0; fi
        sleep 10
        waited=$((waited + 10))
    done
    echo "The bot is '$state' after ${WAIT_HEALTHY}s." >&2
    return 1
}

# ---------------------------------------------------------------- look
look() {
    connect
    mkdir -p "$KEEP"
    {
        say "The VPS ($(date '+%Y-%m-%d %H:%M %Z'))"
        remote '
            section() { printf "\n-- %s\n" "$1"; }
            . /etc/os-release; echo "$PRETTY_NAME, $(nproc) threads, $(uptime -p)"
            section "Disks"; df -h -x tmpfs -x devtmpfs -x overlay
            section "Containers"; docker ps -a --format "{{.Names}}  {{.Status}}  {{.Image}}"
            section "Docker volumes"; docker volume ls --format "{{.Name}}"
            section "Services someone added"
            for f in /etc/systemd/system/*.service /etc/systemd/system/*.timer; do
                [ -f "$f" ] && [ ! -L "$f" ] && echo "$(basename "$f"): $(systemctl is-active "$(basename "$f")")"
            done
            section "Cron jobs"; ls /etc/cron.d /var/spool/cron/crontabs 2>/dev/null
            section "Listening to the network"
            ss -Hltnup | awk "{print \$1, \$5, \$7}" | grep -v "127\.0\.0\|\[::1\]" | sort -u
            section "Sizes"
            du -xh --max-depth=2 /srv; du -shx /home/* /root /opt /etc /var/lib/docker/volumes /var/www 2>/dev/null
            section "Settings that are filled in (names only)"
            for f in /srv/front-desk/repo/server/.env /srv/front-desk/repo/.env /srv/spotifyforge/client.env \
                     /etc/front-desk-backup/settings /etc/monkey-backup.env /etc/monkey-deploy.env; do
                [ -f "$f" ] && echo "$f: $(sed -n "s/^\([A-Za-z_][A-Za-z_0-9]*\)=..*/\1/p" "$f" | tr "\n" " ")"
            done
            section "Last off-site backups"
            for u in front-desk-backup monkey-backup; do
                echo "$u: $(systemctl show -p Result --value $u) at $(systemctl show -p ExecMainExitTimestamp --value $u)"
            done
            true'
        say 'This machine'
        ready || true
    } 2>&1 | tee "$KEEP/look.txt"
    echo
    echo "Saved in $KEEP/look.txt. It has no passwords in it. Paste it to Claude."
}

# "ready": what this machine still lacks. Prints a line for each point; false when something must be fixed.
ready() {
    local bad=0 cmd
    echo "$(sed -n 's/^PRETTY_NAME=//p' /etc/os-release | tr -d '"'), up $(awk '{printf "%d days", $1/86400}' /proc/uptime), clock $(date '+%Z')"
    echo "$(sed -n 's/^model name[^:]*: //p' /proc/cpuinfo | sed 1q), $(nproc) threads, $(free -g | awk '/^Mem/ {print $2 " GB memory, " $7 " GB free"}')"
    echo "Free disk in ${KEEP%/*}: $(df -h --output=avail "${KEEP%/*}" | tail -1 | tr -d ' ')"
    for cmd in docker git age python3 curl ssh-keygen rsync zip; do   # rsync, zip: Monkey SMP's updates and backups
        command -v "$cmd" >/dev/null || { echo "MISSING: $cmd"; bad=1; }
    done
    docker compose version >/dev/null 2>&1 || { echo 'MISSING: docker compose'; bad=1; }
    # Omarchy starts Docker only when something calls it, so a restart would leave the bot off.
    [ "$(systemctl is-enabled docker.service 2>/dev/null)" = enabled ] ||
        echo 'NOTE: Docker does not start with the machine yet. "install" turns that on.'
    if [[ $(lsblk -rno TYPE) == *crypt* ]]; then
        echo 'NOTE: the disk is encrypted. After a restart or a power cut the bot stays off until someone types the disk password.'
    fi
    [ "$(systemctl is-enabled sleep.target 2>/dev/null)" = masked ] ||
        echo 'NOTE: this machine can go to sleep, and the bot is off while it does.'
    return "$bad"
}

# ---------------------------------------------------------------- copy
# "copy_disk DIR": the VPS's disk into DIR as minecraft.tar.gz (the server folder) and system.tar.gz (all
# the rest), with SHA256SUMS of every file, taken just before. Left out: what Docker and apt download again.
copy_disk() {
    local roots used free
    # "/" and any other disk mounted somewhere, as ./paths; not the layers Docker mounts for containers.
    roots=$(remote 'findmnt -rno TARGET,SOURCE | sed -n "s|^/\([^ ][^ ]*\) /dev/.*|./\1|p" |
        grep -v "^./var/lib/docker/\|^./var/lib/containerd\|^./boot/efi\|^./snap/"; true' | sort -u | tr '\n' ' ')
    roots=". $roots"
    used=$(remote 'df -B1 --output=used / | tail -1' | tr -d ' ')
    free=$(df -B1 --output=avail "$1" | tail -1 | tr -d ' ')
    [ "$free" -gt "$used" ] || die "the VPS holds $((used >> 30)) GB and this disk has $((free >> 30)) GB free."
    echo "Copying $((used >> 30)) GB at most, to $1"

    local skip='var/lib/docker/overlay2 var/lib/docker/image var/lib/docker/buildkit var/lib/docker/rootfs var/lib/containerd var/cache var/lib/apt/lists swapfile swap.img lost+found'
    local prune='' exclude='' p
    for p in $skip; do
        prune="$prune -path ./$p -prune -o"
        exclude="$exclude --exclude=./$p"
    done

    say 'Listing every file on the VPS with its checksum (a few minutes)'
    remote "cd / && find $roots -xdev $prune -type f -print0 | sort -zu | nice -n 19 xargs -0 -r sha256sum -z -- || [ \$? = 123 ]" \
        2>/dev/null >"$1/SHA256SUMS" || die "the connection broke while listing the files. Run this again."
    [ -s "$1/SHA256SUMS" ] || die 'the list of files came back empty.'

    say 'Copying the Minecraft server'
    # While it runs, the world is written out and saving pauses until the copy is done; the backup lock
    # keeps the hourly backup from turning saving on halfway. A stopped server is copied as it is.
    # tar's exit 1 means a file changed while it was read: the comparison below lists those.
    if remote "[ -d $MINECRAFT/server ]"; then
        remote "exec 8>/run/monkey-backup.lock; flock -w 3600 8 || exit 1
            rcon() { cd $MINECRAFT/docker && docker compose exec -T monkey monkey rcon \"\$1\" </dev/null >&2; }
            if rcon list; then
                trap 'rcon save-on' EXIT; trap 'exit 1' HUP INT TERM PIPE
                rcon save-off && rcon 'save-all flush' || exit 1
                sleep 3
            fi
            cd / && nice -n 19 tar --warning=no-file-changed -cf - .$MINECRAFT/server | nice -n 19 gzip -1
            exit 0" >"$1/minecraft.tar.gz"
    else
        echo "There is no $MINECRAFT/server on the VPS."
        tar -czf "$1/minecraft.tar.gz" -T /dev/null
    fi

    say 'Copying everything else'
    remote "cd / && nice -n 19 tar --warning=no-file-changed --warning=no-file-ignored --anchored --one-file-system $exclude \
        --exclude=.$MINECRAFT/server -cf - $roots | nice -n 19 gzip -1" >"$1/system.tar.gz"

    say "Copying the bot's database"
    remote "$PACK" 2>/dev/null >"$1/front-desk-db.tar.gz"
    db_ok "$1/front-desk-db.tar.gz" || die "the bot's database didn't arrive whole. Run this again."
}

# "copy [--strict]": into DIR.partial first, so a folder without that ending is always a checked copy.
copy() {
    local dir
    dir="$KEEP/$(date +%Y-%m-%d-%H%M)${1:+-last}"
    connect
    mkdir -p "$dir.partial"
    copy_disk "$dir.partial"
    say 'Comparing the copy with the VPS, file by file'
    python3 "$HERE/check_copy.py" ${1:+"$1"} "$dir.partial" ||
        die "the copy in $dir.partial is NOT complete. Don't cancel the VPS. Run this again."
    mv "$dir.partial" "$dir"
    say "The copy is complete: $dir ($(du -sh "$dir" | cut -f1))"
}

# ---------------------------------------------------------------- install
install_here() {
    say 'Setting Front Desk up on this machine. It does not start the bot.'
    ready || die 'install what is missing (on Omarchy: sudo pacman -S --needed docker docker-compose docker-buildx git age python curl openssh rsync zip), then run this again.'
    sudo systemctl enable --now docker.service
    # The deploy keys it makes are replaced by the VPS's own at the switch, so don't show them ("rebuild" does).
    sudo sh "$SRC/deploy/vps/install.sh" | { grep -v '^Deploy key\|^Not started\|^Next: ' || true; }
    say "Ready. Nothing was started here${1:+ yet}."
}

# ---------------------------------------------------------------- switch
# The bot's settings and keys, and SpotifyForge's folder. tar keeps owners by name, and install.sh made
# the same users on both machines.
FILES='srv/front-desk/repo/server/.env srv/front-desk/.ssh etc/front-desk-backup srv/spotifyforge'
SEND="cd / && tar -cf - \$(ls -d $FILES 2>/dev/null)"
TAKE='tar -C / -xpf -'

start_timers() {   # here|remote
    "$1" "cd /etc/systemd/system
        on='front-desk-watchdog.timer front-desk-site-data.timer'
        [ ! -f /etc/front-desk-backup/settings ] || on=\"\$on front-desk-backup.timer\"
        [ ! -f /srv/spotifyforge/client.env ] || on=\"\$on front-desk-spotify-history.timer front-desk-spotify-weekly.timer\"
        systemctl enable --now \$on"
}

switch() {
    connect
    [ -d "$REPO/.git" ] || sudo test -d "$REPO/.git" || die "run 'move.sh install' first."
    here "docker image inspect front-desk-bot >/dev/null 2>&1" || die "run 'move.sh install' first: there is no bot image here."
    [ -z "$(here "$RUNNING")" ] || die 'the bot already runs here.'
    ls -d "$KEEP"/20*[0-9] >/dev/null 2>&1 || die "run 'move.sh copy' first: there is no checked copy in $KEEP."
    confirm 'The bot goes offline for about five minutes while it moves here.'

    say 'Stopping the bot on the VPS'
    remote "cd $REPO && runuser -u frontdesk -- python3 server/watchdog.py --alert-only --pause 120" || true
    remote "$STOP" || die "the bot is still running on the VPS, so it was not started here. Undo with 'move.sh back'."

    say 'Bringing its data here'
    local db
    db="$KEEP/switch-$(date +%Y-%m-%d-%H%M).tar.gz"
    remote "$PACK" 2>/dev/null >"$db" && db_ok "$db" ||
        die "the database didn't arrive whole, so nothing was started here. Undo with 'move.sh back'."
    remote "$SEND" | sudo $TAKE
    here "$UNPACK" <"$db"

    say 'Starting it here'
    here "cd $REPO && docker compose up -d"
    if ! wait_healthy here; then
        here "cd $REPO && docker compose logs --tail 40" || true
        die "the bot isn't healthy here. Put it back on the VPS with 'move.sh back'."
    fi
    start_timers here
    # Each job once now, so a missing key shows today and not next week.
    local u
    for u in site-data backup spotify-history; do
        [ "$(systemctl is-enabled "front-desk-$u.timer" 2>/dev/null)" != enabled ] || sudo systemctl start "front-desk-$u" ||
            echo "front-desk-$u did not work: journalctl -u front-desk-$u -n 30"
    done
    say "Front Desk runs on this machine now, and only here. Look at #mod-log in Discord for its \"back online\" note."
}

# ---------------------------------------------------------------- rebuild
BACKUPS=gr8monk3ys/front-desk-backups
CODE=gr8monk3ys/discord-server
# Reads the database on stdin into the container's data folder. One that is already there is kept, with its
# -wal: after a power cut the newest changes are only in that file.
PUT_DB="cd $REPO && docker compose run --rm --no-deps -T bot sh -c 'set -e; cd /app/bot/data; cat > restore.tmp
    old=front_desk.db.before-\$(date +%s)
    if [ -e front_desk.db ]; then
        mv front_desk.db \$old
        for end in -wal -shm; do [ ! -e front_desk.db\$end ] || mv front_desk.db\$end \$old\$end; done
    fi
    rm -f front_desk.db-wal front_desk.db-shm; mv restore.tmp front_desk.db'"

# "ask PROMPT": reads one line without showing it.
ask() { local answer=''; read -rs -p "$1" answer || true; echo >&2; printf '%s' "$answer" | tr -d ' \r'; }

# "discord PATH": Discord's answer to the token in $token, which never goes on a command line.
discord() {
    printf 'header = "Authorization: Bot %s"\n' "$token" |
        curl -fsS --max-time 20 --config - -A "DiscordBot (https://github.com/$CODE, 1)" "https://discord.com/api/v10/$1" 2>/dev/null
}

# "newest_backup DIR": the newest off-site backup, decrypted and checked, as DIR/front_desk.db. DIR/key has the key.
newest_backup() {
    local dir=$1 file found
    say 'Fetching the newest off-site backup of the bot'
    { command -v gh >/dev/null && gh repo clone "$BACKUPS" "$dir/backups" -- -q --depth 1 --branch backups 2>/dev/null; } ||
        GIT_TERMINAL_PROMPT=0 git clone -q --depth 1 --branch backups "https://github.com/$BACKUPS.git" "$dir/backups" 2>/dev/null ||
        git clone -q --depth 1 --branch backups "git@github.com:$BACKUPS.git" "$dir/backups" ||
        die "can't read github.com/$BACKUPS from this machine. Run 'gh auth login', then this again."
    file=$(ls "$dir"/backups/front_desk-*.db.gz.age | tail -1) || die "there is no backup in github.com/$BACKUPS. Nothing was changed."
    echo "Newest: ${file##*/}"

    # The private key: a file with it somewhere in the home folder, or pasted.
    while read -r found; do
        cp "$found" "$dir/key"
        if age -d -i "$dir/key" -o "$dir/db.gz" "$file" 2>/dev/null; then echo "The key in $found opens it."; break; fi
        rm -f "$dir/key"
    done < <(find "$HOME" -xdev \( -name node_modules -o -name .cache -o -name .git \) -prune -o \
        -type f -size -9 -exec grep -lIs '^AGE-SECRET-KEY-' {} +)
    while [ ! -s "$dir/db.gz" ]; do
        echo 'The backup is locked with a private key that only you have. Look in your password manager for "age" or'
        echo '"Front Desk backup". It is one line that starts with AGE-SECRET-KEY-1.'
        ask 'Paste it (it is not shown), or press Enter to stop: ' >"$dir/key"
        [ -s "$dir/key" ] || die 'nothing was changed. Without the key: "move.sh rebuild --empty" starts the bot with no history (no coins, levels or streaks).'
        age -d -i "$dir/key" -o "$dir/db.gz" "$file" || { rm -f "$dir/db.gz"; echo 'That key does not open the backup.'; }
    done
    # SQLite calls an empty file "ok" too, so ask for a table the bot always has.
    gzip -dc "$dir/db.gz" >"$dir/front_desk.db" &&
        [ "$(python3 -c 'import sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("SELECT 1 FROM wallets LIMIT 1")
print(db.execute("PRAGMA integrity_check").fetchone()[0])' "$dir/front_desk.db")" = ok ] ||
        die 'the backup is damaged. Nothing was changed. Paste this to Claude.'
    echo 'The backup is whole.'
}

# "settings DIR": asks for what only Discord has and writes DIR/env, the bot's server/.env.
settings() {
    local dir=$1 token='' name guilds count pick guild hook
    say 'The bot needs a new token, because the old one was only on the VPS'
    echo '1. Open https://discord.com/developers/applications and pick Front Desk.'
    echo '2. Bot > Reset Token, and copy it. The old token stops working, so an old copy can never run beside this one.'
    while :; do
        token=$(ask 'Paste the token (it is not shown), or press Enter to stop: ')
        [ -n "$token" ] || die 'nothing was changed.'
        [[ $token =~ ^[A-Za-z0-9._-]+$ ]] && name=$(discord users/@me) && guilds=$(discord users/@me/guilds) && break
        echo 'Discord does not accept that token.'
    done
    echo "Signed in as $(python3 -c 'import json, sys; print(json.load(sys.stdin)["username"])' <<<"$name")."
    guilds=$(python3 -c 'import json, sys; [print(g["id"], g["name"]) for g in json.load(sys.stdin)]' <<<"$guilds")
    count=$(grep -c . <<<"$guilds" || true)
    [ "$count" -gt 0 ] || die 'this bot is in no server, so it is not Front Desk. Nothing was changed.'
    pick=1
    if [ "$count" -gt 1 ]; then
        cut -d' ' -f2- <<<"$guilds" | nl
        read -r -p 'Which one is your own server? Its number: ' pick
        [[ $pick =~ ^[0-9]+$ ]] && [ "$pick" -ge 1 ] && [ "$pick" -le "$count" ] || die 'that is not on the list. Nothing was changed.'
    fi
    guild=$(sed -n "${pick}p" <<<"$guilds")
    echo "Its server: ${guild#* }"
    echo
    echo 'For a message in #mod-log when the bot is down: in Discord, Edit Channel > Integrations > Webhooks > Copy Webhook URL.'
    hook=$(ask 'Paste it (it is not shown), or press Enter to skip: ')
    [ -z "$hook" ] || [[ $hook == https://discord.com/api/webhooks/* ]] || { echo 'That is not a webhook address, so it was skipped.'; hook=''; }
    printf 'DISCORD_TOKEN=%s\nGUILD_ID=%s\nWATCHDOG_WEBHOOK_URL=%s\nFIELD_NOTES_SPOTIFY_HISTORY=/spotify/listening_history.jsonl\n' \
        "$token" "${guild%% *}" "$hook" >"$dir/env"
}

# "github_key REPO FILE TEST": puts a new public key on the repo as a deploy key that may push.
github_key() {
    local title answer
    title="$(sudo cat "$2" | cut -d' ' -f3) on $(uname -n)"
    until here "$3" >/dev/null 2>&1; do
        echo "This machine needs its own key to send data to github.com/$1:"
        if command -v gh >/dev/null && gh auth status >/dev/null 2>&1; then
            read -r -p 'gh can add it to that repo as a deploy key that may push. Type yes to let it: ' answer || true
            [ "$answer" != yes ] ||
                { sudo cat "$2" | cat >"$sock/key.pub" &&
                    gh repo deploy-key add "$sock/key.pub" -R "$1" --title "$title" --allow-write && sleep 3 && continue; }
        fi
        sudo cat "$2"
        echo "Add that line at https://github.com/$1/settings/keys/new with \"Allow write access\" on."
        read -r -p 'Press Enter when it is there. ' || die 'the bot runs, but this key is still missing. Run this again to go on.'
    done
    echo "This machine can send data to $1."
}

rebuild_bot() {
    local dir=$1 key answer=''
    ready || die 'install what is missing (on Omarchy: sudo pacman -S --needed docker docker-compose docker-buildx git age python curl openssh rsync zip), then run this again.'
    sudo systemctl start docker.service
    # First everything that can fail for want of a key, then the changes.
    [ "$2" = --empty ] || newest_backup "$dir"
    ! sudo test -s "$REPO/server/.env" ||
        read -r -p 'Settings from an earlier try are here. Press Enter to keep them, or type new: ' answer || true
    if [ "$answer" = new ] || ! sudo test -s "$REPO/server/.env"; then settings "$dir"; fi
    install_here yet
    [ ! -f "$dir/env" ] || sudo install -m 600 -o root -g root "$dir/env" "$REPO/server/.env"
    if [ -f "$dir/front_desk.db" ]; then
        # The next backups are locked with the same key.
        key=$(age-keygen -y "$dir/key" 2>/dev/null || sed -n 's/^# public key: //p' "$dir/key")
        [ -z "$key" ] || printf 'BACKUP_REMOTE=git@github.com:%s.git\nAGE_RECIPIENT=%s\n' "$BACKUPS" "$key" |
            sudo sh -c 'umask 077; cat > /etc/front-desk-backup/settings'
        # One that already ran here is newer than the backup.
        answer=backup
        ! sudo test -e "$REPO/bot/data/front_desk.db" ||
            read -r -p 'There is already a database here. Press Enter to keep it, or type backup to replace it: ' answer || true
    fi
    if [ -f "$dir/front_desk.db" ] && [ "$answer" = backup ]; then
        say 'Putting the database back'
        here "$PUT_DB" <"$dir/front_desk.db" || die 'the database could not be put back. Nothing was started. Paste this to Claude.'
    fi

    say 'Starting it here'
    here "cd $REPO && docker compose up -d"
    if ! wait_healthy here; then
        here "cd $REPO && docker compose logs --tail 40; docker compose down" || true
        die "the bot isn't healthy, so it was stopped. Paste this to Claude."
    fi
}

rebuild() {
    local ssh u
    # A second run, for example because a key on GitHub was still missing, only finishes the timed jobs.
    [ -n "$(here "$RUNNING")" ] || rebuild_bot "$sock" "${1:-}"

    say 'Its timed jobs'
    ssh='ssh -o BatchMode=yes -o IdentitiesOnly=yes'
    github_key "$CODE" /srv/front-desk/.ssh/id_ed25519.pub \
        "runuser -u frontdesk -- env GIT_SSH_COMMAND='$ssh -i /srv/front-desk/.ssh/id_ed25519' git -c safe.directory='*' -C $REPO push -q --dry-run git@github.com:$CODE.git HEAD:refs/heads/key-test"
    if sudo test -f /etc/front-desk-backup/settings; then
        github_key "$BACKUPS" /etc/front-desk-backup/id_ed25519.pub \
            "GIT_SSH_COMMAND='$ssh -i /etc/front-desk-backup/id_ed25519 -o UserKnownHostsFile=/etc/front-desk-backup/known_hosts' git -C $REPO push -q --dry-run git@github.com:$BACKUPS.git HEAD:refs/heads/key-test"
    fi
    start_timers here
    for u in site-data backup; do
        [ "$(systemctl is-enabled "front-desk-$u.timer" 2>/dev/null)" != enabled ] || sudo systemctl start "front-desk-$u" ||
            echo "front-desk-$u did not work: journalctl -u front-desk-$u -n 30"
    done
    say 'Front Desk runs on this machine. Look at Discord: it should be online.'
}

# ---------------------------------------------------------------- check
check() {
    local bad=0 u
    say 'This machine'
    echo "bot: $(here "$STATE")"
    [ "$(here "$STATE")" = healthy ] || bad=1
    [ "$(systemctl is-enabled docker.service)" = enabled ] || { echo 'Docker does not start with the machine: run move.sh install'; bad=1; }
    for u in watchdog site-data backup spotify-history spotify-weekly; do
        [ "$(systemctl is-enabled "front-desk-$u.timer" 2>/dev/null)" = enabled ] || { echo "front-desk-$u: off"; continue; }
        echo "front-desk-$u: on, last run $(systemctl show -p Result --value "front-desk-$u.service") ($(systemctl show -p ExecMainExitTimestamp --value "front-desk-$u.service"))"
        [ "$(systemctl show -p Result --value "front-desk-$u.service")" = success ] || bad=1
    done
    if sudo test -d "$MINECRAFT/server"; then
        rcon_here list 2>/dev/null || { echo 'Minecraft does not answer.'; bad=1; }
        echo "Minecraft backup: last run $(systemctl show -p Result --value monkey-backup) ($(systemctl show -p ExecMainExitTimestamp --value monkey-backup))"
    fi
    say 'The VPS'
    if ! "${SSH[@]}" -o ConnectTimeout=10 "$VPS" true </dev/null; then
        echo "can't sign in there. That's right only once you have cancelled it."
    else
        connect
        if [ -n "$(remote "$RUNNING")" ]; then
            echo 'the bot ALSO runs there. Stop one of them now.'
            bad=1
        else
            echo 'the bot is stopped there.'
        fi
    fi
    [ "$bad" = 0 ] || die 'not everything is right yet (above).'
    say 'All good.'
}

# ---------------------------------------------------------------- back
back() {
    connect
    confirm 'This stops the bot here and starts it on the VPS again, with everything that happened since.'
    say 'Stopping it here'
    here "$STOP" || die 'the bot is still running here, so it was not started on the VPS.'
    if sudo test -f "$REPO/bot/data/front_desk.db"; then
        say 'Sending its data back'
        local db
        db="$KEEP/back-$(date +%Y-%m-%d-%H%M).tar.gz"
        here "$PACK" 2>/dev/null >"$db" && db_ok "$db" || die 'the database here could not be packed. Nothing was started on the VPS.'
        remote_in "$UNPACK" <"$db"
        # Spotify may have replaced the login since the switch, so the newest one goes back too.
        here 'tar -C / -cf - srv/spotifyforge' | remote_in "$TAKE"
    fi
    say 'Starting it on the VPS'
    remote "cd $REPO && docker compose up -d"
    wait_healthy remote || die 'the bot is not healthy on the VPS either. Paste this to Claude.'
    start_timers remote
    say 'Front Desk runs on the VPS again.'
}

# ---------------------------------------------------------------- last-copy
last_copy() {
    connect
    [ -z "$(remote "$RUNNING")" ] || die "the bot still runs on the VPS. Run 'move.sh switch' first."
    [ "$(here "$STATE")" = healthy ] || die "the bot isn't healthy here. Run 'move.sh check'."
    confirm 'This stops the Minecraft server, and everything else in Docker on the VPS, for good.'
    say 'Stopping everything on the VPS'
    # What was switched on there, for "minecraft" to switch on here. A second last-copy finds nothing on.
    [ -s "$KEEP/minecraft-units" ] ||
        remote "systemctl list-unit-files 'monkey-*' --state=enabled --no-legend | cut -d' ' -f1" >"$KEEP/minecraft-units"
    remote "cd /etc/systemd/system && systemctl disable --now \$(ls monkey-*.timer monkey-*.path 2>/dev/null) 2>/dev/null
        systemctl stop 'monkey-*.service'
        ids=\$(docker ps -q); [ -z \"\$ids\" ] || docker stop -t 150 \$ids >/dev/null
        [ -z \"\$(docker ps -q)\" ]" || die 'something is still running on the VPS. Paste this to Claude.'
    copy --strict
    say "Every file on the VPS is on this machine, byte for byte. Next: 'move.sh minecraft'."
}

# ---------------------------------------------------------------- minecraft
rcon_here() { here "cd $MINECRAFT/docker && docker compose exec -T monkey monkey rcon '$1'" </dev/null; }

# "enough_memory": stops when Minecraft wants more memory than is free, unless it runs already.
enough_memory() {
    local memory
    memory=$(sudo sed -n 's/^MEMORY_GB=//p' "$MINECRAFT/docker/.env")
    [ "$(free -g | awk '/^Mem/ {print $7}')" -gt "$((${memory:-10} + 2))" ] || [ -n "$(here 'docker ps -q --filter name=monkey-smp')" ] ||
        die "Minecraft wants ${memory:-10} GB and this machine hasn't that much free now. Close something (the Claude Code jobs use up to 24 GB), then run this again."
}

# "wait_minecraft": waits until the server answers, up to 20 minutes.
wait_minecraft() {
    local waited=0
    until rcon_here list 2>/dev/null; do
        [ "$waited" -lt "${WAIT_MINECRAFT:-1200}" ] || {
            here "cd $MINECRAFT/docker && docker compose logs --tail 40 monkey"
            die "Minecraft doesn't answer yet. Run this again in a while, or paste this to Claude."
        }
        sleep 15
        waited=$((waited + 15))
    done
}

# "monkey_user": the server's own user, as on the VPS. The timers run as it and call Docker, so it is in Docker's group.
monkey_user() {
    getent passwd monkey >/dev/null ||
        sudo useradd --system --user-group --create-home --home-dir /home/monkey --shell /bin/sh monkey
    sudo usermod -aG docker monkey
}

minecraft() {
    local last unit units=''
    last=$(ls -d "$KEEP"/20*-last 2>/dev/null | tail -1) || true
    [ -n "$last" ] || die "run 'move.sh last-copy' first, so that only one copy of the world is ever live."
    if ! sudo test -d "$MINECRAFT/server"; then
        confirm "This puts Monkey SMP on this machine from $last."
        monkey_user
        say 'Unpacking'
        # Owners go by name, so the numbers may differ between the machines. The server folder goes last:
        # it is what says "done" above.
        sudo tar -C / -xpf "$last/system.tar.gz" --wildcards ./srv/monkey './etc/monkey-*.env' \
            './etc/systemd/system/monkey-*' ./opt/monkey ./usr/local/bin/restic ||
            echo 'NOTE: the lines above name what the VPS did not have.'
        here "sed -i 's/^PUID=..*/PUID=$(id -u monkey)/; s/^PGID=..*/PGID=$(id -g monkey)/' $MINECRAFT/docker/.env"
        sudo tar -C / -xpf "$last/minecraft.tar.gz"
        sudo systemctl daemon-reload
    fi
    enough_memory

    say 'Starting Monkey SMP (the first start can take 15 minutes)'
    here "cd $MINECRAFT/docker && docker compose up -d --build"
    wait_minecraft
    # Its timed jobs, backups to R2 included. Not the staff page and the website's status: they need a public
    # web address, which only the VPS had.
    while read -r unit; do
        case $unit in monkey-staff* | monkey-panel* | monkey-status* | '') ;; *) units="$units $unit" ;; esac
    done <"$KEEP/minecraft-units"
    [ -z "$units" ] || here "systemctl enable --now$units"
    say "Monkey SMP runs on this machine. Next: 'move.sh players'."
}

# ---------------------------------------------------------------- rebuild-minecraft
SMP=gr8monk3ys/monkey-smp-server
SMP_REPO=/srv/monkey/repo
R2_ENV=/etc/monkey-backup.env

# "r2 ARGS": restic, reading only, with the settings in $R2_ENV.
r2() { here "set -a; RESTIC_REPOSITORY=\$(sed -n 's/^RESTIC_REPOSITORY=//p' $R2_ENV); RESTIC_PASSWORD=\$(sed -n 's/^RESTIC_PASSWORD=//p' $R2_ENV)
    AWS_ACCESS_KEY_ID=\$(sed -n 's/^AWS_ACCESS_KEY_ID=//p' $R2_ENV); AWS_SECRET_ACCESS_KEY=\$(sed -n 's/^AWS_SECRET_ACCESS_KEY=//p' $R2_ENV)
    AWS_DEFAULT_REGION=auto; exec restic --no-lock --no-cache $1"; }

# "as_monkey CMD...": runs CMD as the server's user, from a folder it can read.
as_monkey() { sudo sh -c 'cd / && exec runuser -u monkey -- "$@"' - "$@"; }

# "r2_settings": asks for the backup's address, keys and password until they open it, and keeps them in $R2_ENV.
r2_settings() {
    local address id secret password
    say "Monkey SMP's backup is in Cloudflare R2, in the bucket monkey-smp-backups"
    echo '1. In Cloudflare: R2 > Manage API tokens > Create an API token, "Object Read & Write", for that bucket only.'
    echo '   It shows an Access Key ID, a Secret Access Key and an address that ends in .r2.cloudflarestorage.com.'
    echo '2. The backup'"'"'s own password (RESTIC_PASSWORD) is in your password manager. Nobody can make a new one.'
    while :; do
        read -r -p 'The address (or Enter to stop): ' address || true
        [ -n "$address" ] || die 'the backup is not open yet. Run this again when you have all four.'
        address=${address#https://}; address=${address%%/*}
        [[ $address =~ ^[a-z0-9.]+\.r2\.cloudflarestorage\.com$ ]] || { echo 'That is not an R2 address.'; continue; }
        id=$(ask 'Access Key ID (not shown): ')
        secret=$(ask 'Secret Access Key (not shown): ')
        read -rs -p 'The backup password (not shown): ' password || true; echo
        printf 'RESTIC_REPOSITORY=s3:https://%s/monkey-smp-backups\nAWS_ACCESS_KEY_ID=%s\nAWS_SECRET_ACCESS_KEY=%s\nAWS_DEFAULT_REGION=auto\nRESTIC_PASSWORD=%s\n' \
            "$address" "$id" "$secret" "$password" | sudo sh -c "umask 077; cat > $R2_ENV"
        if r2 'cat config' >/dev/null; then echo 'The backup opens.'; return 0; fi
        sudo rm -f "$R2_ENV"
        echo 'The backup does not open with these (the line above says why). Try again.'
    done
}

rebuild_minecraft() {
    local snapshot tag owner job world='' failed=''
    # Every step below leaves alone what is there already, so a second run carries on where the first stopped.
    ready && command -v restic >/dev/null || die 'install what is missing (on Omarchy: sudo pacman -S --needed docker docker-compose docker-buildx git age python curl openssh rsync zip restic), then run this again.'
    sudo systemctl enable --now docker.service
    sudo test -s "$R2_ENV" || r2_settings
    # The newest one, but not one taken while the server could not be asked to save first ("unflushed").
    snapshot=$(r2 'snapshots --json --tag world' | python3 -c '
import json, sys
whole = [s for s in json.load(sys.stdin) if "unflushed" not in (s.get("tags") or [])]
last = max(whole, key=lambda s: s["time"])
print(last["short_id"], last["time"][:16].replace("T", " "), "UTC")') || die 'the backup has no snapshot to restore. Paste this to Claude.'
    echo "Newest backup of the world: ${snapshot#* }"

    monkey_user
    sudo install -d -o monkey -g monkey -m 755 /srv/monkey
    sudo test -d "$SMP_REPO/.git" || as_monkey git clone -q "https://github.com/$SMP.git" "$SMP_REPO"
    tag=$(as_monkey git -C "$SMP_REPO" tag -l 'v[0-9]*' --sort=-v:refname | sed -n 1p)
    if ! sudo test -s "$MINECRAFT/docker/.env"; then
        say "Setting up release $tag, the newest one"
        read -r -p "Minecraft's rules for running a server are at https://aka.ms/MinecraftEULA. Type yes if you agree to them: " owner || true
        [ "$owner" = yes ] || die 'the server only starts once you agree. Nothing was started.'
        read -r -p 'Your Minecraft name (the server makes you its admin): ' owner || true
        [[ $owner =~ ^[A-Za-z0-9_]{3,16}$ ]] || die 'that is not a Minecraft name. Run this again.'
        as_monkey git -C "$SMP_REPO" checkout -q --detach "$tag"
        sudo sh -c "umask 027; grep -v '^DEPLOY_WINDOW=' $SMP_REPO/deploy/monkey-deploy.env.example > /etc/monkey-deploy.env
            echo DEPLOY_WINDOW=04:00-05:00 >> /etc/monkey-deploy.env; chown root:monkey /etc/monkey-deploy.env"
        # The first run only puts the release's files in place, then asks for docker/.env.
        as_monkey sh "$SMP_REPO/deploy/monkey-deploy.sh" || true
        sudo test -f "$MINECRAFT/docker/.env.example" || die 'the release was not put in place (above). Paste this to Claude.'
        printf 'EULA=TRUE\nOWNER=%s\nMEMORY_GB=10\nGAME_PORT=25565\nVOICE_PORT=24454\nMAP_PORT=127.0.0.1:8100\nTZ=America/Los_Angeles\nPUID=%s\nPGID=%s\n' \
            "$owner" "$(id -u monkey)" "$(id -g monkey)" | sudo sh -c "cat > $MINECRAFT/docker/.env.new"
    fi
    if ! sudo test -d "$MINECRAFT/server"; then
        say 'Bringing the world back (a few GB, so this can take a while)'
        here "rm -rf $MINECRAFT/restore.partial"
        r2 "restore ${snapshot%% *}:$MINECRAFT/server --target $MINECRAFT/restore.partial" || die 'the world did not arrive whole. Run this again.'
        sudo test -f "$MINECRAFT/restore.partial/world/level.dat" || die 'the backup has no world in it. Paste this to Claude.'
        here "chown -R monkey: $MINECRAFT/restore.partial && mv $MINECRAFT/restore.partial $MINECRAFT/server"
        world=", with the world from ${snapshot#* }"
    fi
    # Last, because this file is what says "set up" above.
    ! sudo test -f "$MINECRAFT/docker/.env.new" || here "chown monkey: $MINECRAFT/docker/.env.new && mv $MINECRAFT/docker/.env.new $MINECRAFT/docker/.env"
    enough_memory

    say 'Starting Monkey SMP (the first start downloads about 500 MB and can take 15 minutes)'
    if sudo test -s "$MINECRAFT/.deployed"; then
        here "cd $MINECRAFT/docker && docker compose up -d --build"
    else
        here "rm -f $MINECRAFT/.deploy-failed"
        as_monkey sh "$SMP_REPO/deploy/monkey-deploy.sh" --now || true
    fi
    wait_minecraft

    say 'Its timed jobs and backups'
    # Root runs only its own copies of the backup scripts, from its own clone (monkey-smp-server, docs/LIVE.md).
    here "umask 022; [ -d /opt/monkey/src/.git ] || git clone -q https://github.com/$SMP.git /opt/monkey/src; git -C /opt/monkey/src checkout -q --detach $tag
        sh /opt/monkey/src/deploy/install-root.sh" || failed="$failed root-copies"
    here "cp $SMP_REPO/deploy/monkey-deploy.service $SMP_REPO/deploy/monkey-deploy.timer $SMP_REPO/deploy/monkey-backup.service $SMP_REPO/deploy/monkey-backup.timer \
        $SMP_REPO/deploy/monkey-restart.service $SMP_REPO/deploy/monkey-restart.timer /etc/systemd/system/ && systemctl daemon-reload"
    for job in day week drops border outposts omens sieges; do
        ! sudo test -f "$SMP_REPO/deploy/monkey-$job.sh" || here "sh $SMP_REPO/deploy/monkey-$job.sh --install" >/dev/null || failed="$failed $job"
    done
    here 'systemctl enable --now monkey-deploy.timer monkey-restart.timer'
    if sudo systemctl start monkey-backup; then here 'systemctl enable --now monkey-backup.timer'; else failed="$failed backup"; fi
    echo "On: $(systemctl list-unit-files 'monkey-*.timer' --state=enabled --no-legend | cut -d' ' -f1 | tr '\n' ' ')"
    [ -z "$failed" ] || echo "These did not work yet, so paste this to Claude:$failed"
    say "Monkey SMP runs on this machine$world. Next: 'move.sh players'."
}

# ---------------------------------------------------------------- players
players() {
    local key
    echo "Paste the secret key playit.gg shows for a new Docker agent. It isn't shown as you type."
    read -rs key
    [ -n "$key" ] || die 'no key, so nothing was changed.'
    # In a folder only root can open, and not on a command line.
    printf '%s' "$key" | sudo sh -c 'umask 077; mkdir -p /etc/playit; cat > /etc/playit/secret; chmod 644 /etc/playit/secret'
    here 'docker rm -f playit >/dev/null 2>&1; docker run -d --name playit --restart unless-stopped --network host \
        -e SECRET_KEY_FILE=/secret -v /etc/playit/secret:/secret:ro ghcr.io/playit-cloud/playit-agent:latest >/dev/null'
    sleep 10
    here 'docker logs --tail 15 playit'
    say 'playit.gg should now show this agent as online.'
}

case "${1:-}" in
    look) look ;;
    copy) copy ;;
    install) install_here ;;
    switch) switch ;;
    check) check ;;
    back) back ;;
    last-copy) last_copy ;;
    minecraft) minecraft ;;
    players) players ;;
    rebuild) rebuild "${2:-}" ;;
    rebuild-minecraft) rebuild_minecraft ;;
    *) sed -n '2,/^set /s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac
