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
    # The deploy keys it makes are replaced by the VPS's own at the switch, so don't show them.
    sudo sh "$SRC/deploy/vps/install.sh" | { grep -v '^Deploy key\|^Not started\|^Next: ' || true; }
    say 'Ready. The bot is still running on the VPS.'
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

minecraft() {
    local last memory unit units='' waited=0
    last=$(ls -d "$KEEP"/20*-last 2>/dev/null | tail -1) || true
    [ -n "$last" ] || die "run 'move.sh last-copy' first, so that only one copy of the world is ever live."
    if ! sudo test -d "$MINECRAFT/server"; then
        confirm "This puts Monkey SMP on this machine from $last."
        # Its own user, as on the VPS. The timers run as it and call Docker, so it is in Docker's group.
        getent passwd monkey >/dev/null ||
            sudo useradd --system --user-group --create-home --home-dir /home/monkey --shell /bin/sh monkey
        sudo usermod -aG docker monkey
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
    memory=$(sudo sed -n 's/^MEMORY_GB=//p' "$MINECRAFT/docker/.env")
    [ "$(free -g | awk '/^Mem/ {print $7}')" -gt "$((${memory:-10} + 2))" ] || [ -n "$(here 'docker ps -q --filter name=monkey-smp')" ] ||
        die "Minecraft wants ${memory:-10} GB and this machine hasn't that much free now. Close something (the Claude Code jobs use up to 24 GB), then run this again."

    say 'Starting Monkey SMP (the first start can take 15 minutes)'
    here "cd $MINECRAFT/docker && docker compose up -d --build"
    until rcon_here list 2>/dev/null; do
        [ "$waited" -lt "${WAIT_MINECRAFT:-1200}" ] || {
            here "cd $MINECRAFT/docker && docker compose logs --tail 40 monkey"
            die "Minecraft doesn't answer yet. Run this again in a while, or paste this to Claude."
        }
        sleep 15
        waited=$((waited + 15))
    done
    # Its timed jobs, backups to R2 included. Not the staff page and the website's status: they need a public
    # web address, which only the VPS had.
    while read -r unit; do
        case $unit in monkey-staff* | monkey-panel* | monkey-status* | '') ;; *) units="$units $unit" ;; esac
    done <"$KEEP/minecraft-units"
    [ -z "$units" ] || here "systemctl enable --now$units"
    say "Monkey SMP runs on this machine. Next: 'move.sh players'."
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
    *) sed -n '2,/^set /s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac
