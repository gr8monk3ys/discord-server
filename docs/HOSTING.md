# Hosting Front Desk

Front Desk runs in Docker on one Linux machine, next to Monkey SMP (next section). That is a rented VPS until
the owner runs "Moving off the VPS" below, and his own Linux machine from then on (his decision, 2026-12-21);
the folders, users and timers are the same on both. Until 2026-11 it ran on his Windows PC, and the options
further down are the guide that move came from. The bot
only makes outgoing connections to Discord. It needs no domain, no open ports and no public IP
address, on any of them.

## The live host

| | |
|---|---|
| Code and data | `/srv/front-desk/repo`, a checkout owned by root. Data is its gitignored `bot/data`, the one part owned by the system user `frontdesk` (uid 10001, the container's user); secrets are `server/.env`, root's, mode 600 |
| Bot | Container `front-desk` (`docker-compose.yml`). `restart: unless-stopped` and Docker's own start at boot bring it back after a crash or a reboot; `bot/run_container.sh` stops a bot whose heartbeat is 10 minutes old |
| Downtime alerts | `front-desk-watchdog.timer`, every 5 minutes: `server/watchdog.py --alert-only` posts to #mod-log |
| Site data | `front-desk-site-data.timer`, every 30 minutes: `server/publish_site_data.py`, pushing to `site-data` with `frontdesk`'s SSH key, a deploy key with write access on this repository |
| Listening log | `front-desk-spotify-history.timer`, hourly: SpotifyForge's `history sync` in a one-shot container (`deploy/vps/spotify-history`), appending to `/srv/spotifyforge/data/listening_history.jsonl`. The bot mounts that folder read-only at `/spotify` for the field notes' Heard section. The Spotify login is `/srv/spotifyforge/login` (user `spotifyforge`, uid 10002, mode 700) and `client.env` (root's, mode 600), neither in reach of the bot |
| Playlist maintenance | `front-desk-spotify-weekly.timer`, Mondays 08:00 Pacific: SpotifyForge's `curate stats`, `refresh`, `reflow`, `describe` in the same image and login (`weekly.sh`). `reflow` and `describe` write to the owner's Spotify playlists. Its state (`expansions.json` and the other sidecars) is in `/srv/spotifyforge/data`, so keep secrets out of that folder. It and the hourly job share one Spotify grant, so both take `/run/lock/spotifyforge.lock` and never overlap |
| Backups | The bot's nightly 04:00 backup, 14 kept, in `bot/data/backups`, on the same disk as the database. `front-desk-backup.timer` sends an encrypted copy off this machine at 05:00: see "Off-site backups" |
| Neighbours | Monkey SMP owns `/srv/monkey`, the `monkey` user and the `monkey-*` timers. Front Desk shares only Docker and the machine, and is capped at 512 MB. Nothing here needs a port opened |

Everything below is run as root in `/srv/front-desk/repo`. The container can write to `bot/data`,
so don't work on files in there as root (`cp`, `chown` and friends follow any symlink a compromised
bot left): run those through the container, as the restore below does.

| Situation | Do this |
|---|---|
| Is it up? | `docker compose ps` (`healthy` = heartbeat under 3 minutes old) |
| Read the log | `docker compose logs --tail 100`, or `bot/data/bot.log` |
| Restart | `docker compose restart` |
| Update to the latest code | `git pull --ff-only && docker compose up -d --build` |
| Stop on purpose | `runuser -u frontdesk -- python3 server/watchdog.py --alert-only --pause 60`, then `docker compose stop` |
| Run a setup script | `docker compose exec bot python /app/server/public_mode.py` (a dry run; add `--apply` to change Discord) |
| Timers | `systemctl list-timers 'front-desk-*'`; `journalctl -u front-desk-site-data -n 20` |
| Is the listening log moving? | `systemctl status front-desk-spotify-history`; `tail -n 1 /srv/spotifyforge/data/listening_history.jsonl` |
| Did the playlist maintenance run? | `journalctl -u front-desk-spotify-weekly -n 40` (a `step '...' exited N` line names what failed); `tail -c 200 /srv/spotifyforge/data/stats_history.jsonl` |
| An alert from a Spotify job in #mod-log | `front-desk-spotify-alert.sh` posts when the weekly job fails, when the hourly one fails 3 times in a row, and once when either works again. A weekly run that only partly worked posts its failed count each time. The journal line in the alert says where to look |
| Run the playlist maintenance now | `systemctl start --no-block front-desk-spotify-weekly`: it writes to Spotify, so only when a run is due |
| Spotify login gone or revoked | In `deploy/vps/spotify-history`: `docker compose run --rm history spotifyforge auth login`. It prints a URL for a browser and asks for the address the browser lands on |
| Restore a nightly backup | `docker compose stop`, then `docker compose run --rm --no-deps bot sh -c 'cp data/front_desk.db data/front_desk.db.bad && cp data/backups/front_desk-YYYY-MM-DD.db data/front_desk.db && rm -f data/front_desk.db-wal data/front_desk.db-shm'`, then `docker compose start` |

Never run `git clean` in that checkout: `bot/data` is gitignored and holds the database.

### Off-site backups

A dead disk or a lost machine takes `bot/data/backups` with the database, so once a day
`front-desk-backup.timer` runs `deploy/vps/front-desk-backup.sh`, which pushes an encrypted copy to the
`backups` branch of the private repository `gr8monk3ys/front-desk-backups`:

- The container makes the copy and sends it through a pipe, so root opens nothing in `bot/data`. It is
  integrity-checked first and is independent of the 04:00 backup. A stopped bot means a failed run.
- `age` encrypts it to a public key. **The private key isn't on the live host or on GitHub: the owner keeps it,
  and without it the backups can't be read by anyone.** A copy in a password manager is what makes this
  survive losing a machine. The host can write backups but not read them.
- The branch holds the newest 14 copies as one commit with no parent, so older copies leave it and it
  doesn't grow (a copy was 76 KB in November 2026). `PRIVACY.md` promises that limit: raising `KEEP`
  means changing that page too. GitHub may hold a dropped file for a while longer, still encrypted.
- It posts to #mod-log once when backups start failing and once when they work again.

The deploy key in `/etc/front-desk-backup` has to be able to force-push, so someone who takes over the host
could erase the branch. They would already have the live database, but not the older copies: clone the
branch to a disk at home now and then if that matters. Only the database is copied: `server/.env` and
`/srv/spotifyforge` are not.

| Situation | Do this |
|---|---|
| Did it run? | `systemctl list-timers front-desk-backup.timer`; `journalctl -u front-desk-backup -n 20` |
| Run one now | `systemctl start front-desk-backup` |
| What is off-site? | `gh api repos/gr8monk3ys/front-desk-backups/git/trees/backups --jq '.tree[].path'` |

To restore, on a machine with `age` and the private key (a Linux shell or Git Bash), not as root on a rented one:

```bash
git clone --depth 1 --branch backups git@github.com:gr8monk3ys/front-desk-backups.git
age -d -i KEY.txt -o front_desk.db.gz front-desk-backups/front_desk-YYYY-MM-DD-HHMM.db.gz.age
gzip -d front_desk.db.gz
```

That file can be opened as it is. To put it back, stop the bot and send it in through the container, as
root on the live host from `/srv/front-desk/repo` (`cat` it over `ssh`; on a new machine, do this at step 5 below instead
of `migrate_host.py`):

```bash
docker compose stop
docker compose run --rm --no-deps -T bot sh -c 'cat > data/front_desk.db.restore' < front_desk.db
docker compose run --rm --no-deps bot sh -c 'cp data/front_desk.db data/front_desk.db.bad; mv data/front_desk.db.restore data/front_desk.db && rm -f data/front_desk.db-wal data/front_desk.db-shm'
docker compose start
```

Try the first three commands once every few months, so a bad key shows up while there is still a database
to copy.

### Setting it up again (a new machine)

For a move from the VPS, use "Moving off the VPS" below: it does all of this. When the old machine is gone, use
"When the VPS is already gone". These are the steps by hand. Docker must be installed, and `age` too where there is no `apt-get` (Arch). The steps are ordered so that two bots never run at once:

1. Copy `deploy/vps/install.sh` over and run `sh install.sh` as root. It makes the user, the
   checkout, the key and the units and builds the image. It starts nothing.
2. Add the key it prints to the repository (Settings, Deploy keys, write access on), and the backup key
   it prints to `gr8monk3ys/front-desk-backups` the same way (a new machine needs a new one; delete the old).
3. Copy the secrets, from wherever the old host is, with no Windows paths in them and no CRs:
   `tr -d '\r' < server/.env | ssh root@VPS 'install -m 600 -o root -g root /dev/stdin /srv/front-desk/repo/server/.env'`.
   `FIELD_NOTES_SPOTIFY_HISTORY` is `/spotify/listening_history.jsonl`, the path inside the container.
4. Stop the old host and make sure it stays stopped (on the PC, step 1 of the cut-over checklist).
5. Pack on the old host, then install the archive here. The bot has never run on this box yet, so
   the data directory has no lock to wait for:

   ```bash
   docker compose run --rm -v "$PWD/migrate.tar.gz:/tmp/migrate.tar.gz:ro" bot \
     python /app/server/migrate_host.py unpack /tmp/migrate.tar.gz --apply
   ```

6. `docker compose up -d`, wait for `healthy`, read #mod-log, and only then
   `systemctl enable --now front-desk-watchdog.timer front-desk-site-data.timer`.
7. Bring SpotifyForge's folder over from the old host, or the Heard section starts empty and the
   playlist maintenance has nothing to work from.
   Stop `front-desk-spotify-history.timer` and `front-desk-spotify-weekly.timer` there first, then copy
   `/srv/spotifyforge`, keeping owners and modes, and
   `systemctl enable --now front-desk-spotify-history.timer front-desk-spotify-weekly.timer`. The log
   and the playlists' pinned tracks (`expansions.json`) have no other current copy, and Spotify itself
   remembers only the last 50 plays.
8. Write `/etc/front-desk-backup/settings` (mode 600), with the key from the `# public key:` line of the
   private key file. Neither value is a secret:

   ```sh
   BACKUP_REMOTE=git@github.com:gr8monk3ys/front-desk-backups.git
   AGE_RECIPIENT=age1...
   ```

   Then `systemctl start front-desk-backup`, check it with `journalctl -u front-desk-backup -n 20`, and
   `systemctl enable --now front-desk-backup.timer`.

What is deliberately not here: the Windows tasks (`Front Desk bot`, `Front Desk watchdog`,
`Front Desk site data`). `/catchup` stays off unless `ANTHROPIC_API_KEY` is set, as it was on the PC.

## Moving off the VPS

`deploy/home/move.sh` moves everything on the VPS to the owner's Linux machine, one step at a time. Run it
on that machine, as your normal user, from a clone of this repo. Each step says what comes next, and two bots
never run at once. It asks for the SSH key's passphrase and for sudo; it prints no password or token.

| Step | What it does | What stops |
|---|---|---|
| `move.sh look` | Lists what is really on the VPS and what this machine still lacks | nothing |
| `move.sh copy` | Copies the VPS's whole disk to `~/vps-copy` and compares every file with its SHA-256 checksum | nothing (Minecraft pauses saving during its part) |
| `move.sh install` | Makes the same users, folders and timers here and builds the image | nothing |
| `move.sh switch` | Stops the bot on the VPS, brings its database, settings, keys and Spotify login over, starts it here | the bot, about five minutes |
| `move.sh check` | Is the bot healthy here and stopped there, and did the timed jobs work | nothing |
| `move.sh back` | Undoes `switch`, and takes along what happened since | the bot, about five minutes |
| `move.sh last-copy` | Stops everything on the VPS, Minecraft too, copies again and wants every file to match | Minecraft |
| `move.sh minecraft` | Starts Monkey SMP here from that last copy | nothing |
| `move.sh players` | Connects the Minecraft server to playit.gg, so players can reach it | nothing |

`~/vps-copy` holds passwords, tokens and member data: keep it off cloud drives, and delete it when the new
home has worked for a while. What `move.sh` leaves on the VPS stays usable until the VPS is cancelled:

- **Bot:** `move.sh back`.
- **Minecraft:** stop it here (`sudo docker stop -t 150 monkey-smp-monkey-1`), then on the VPS
  `cd /srv/monkey/MonkeySMP-Server/docker && docker compose up -d`. What players did here in between stays here.

### When the VPS is already gone

If it was cancelled before `move.sh copy` ran, ask the provider first whether the disk still exists: that copy would
be complete. Without it, `move.sh rebuild` sets Front Desk up from its newest off-site backup. It checks the backup, the
key and the token before it changes anything, prints none of them, and a second run carries on where the first stopped.

| It asks for | Where that is |
|---|---|
| The backups' private key (`AGE-SECRET-KEY-1...`) | The owner's password manager; it also looks through the home folder itself. Without it: `move.sh rebuild --empty` starts with no coins, levels or streaks |
| A new Discord token | [Developer Portal](https://discord.com/developers/applications) > Front Desk > Bot > Reset Token. The old token stops working, so the old disk can't start a second bot |
| A webhook for #mod-log, optional | Edit Channel > Integrations > Webhooks. Without it there are no downtime alerts |
| Two deploy keys on GitHub, one for this repository and one for the backups | `gh` adds them if you say yes, or it shows where to paste them |

What the backup doesn't have, and how each comes back:

- **Other settings in `server/.env`** (ban appeals, Twitch and YouTube, field notes, the Monkey SMP bridge) stay off
  until they are filled in again from `server/.env.example`, as root, followed by `docker compose up -d`. A new
  `APPEAL_SECRET` goes into the Vercel project too.
- **Spotify:** new `client.env` values from the Spotify developer dashboard, then the "Spotify login gone" row above. The
  listening log starts again from the last 50 plays, and the playlists' pinned tracks are lost.
- **Monkey SMP** has its own hourly backup in Cloudflare R2, and `move.sh rebuild-minecraft` brings it back: the newest
  release, the newest whole snapshot of the server folder, the timers and the backup itself. It asks for an R2 token made
  in Cloudflare for the bucket `monkey-smp-backups`, the backup's own password (`RESTIC_PASSWORD`, only in the owner's
  password manager), agreement to Minecraft's rules and the owner's Minecraft name. It needs `restic` and about 12 GB of
  free memory, and a second run carries on where the first stopped. Off afterwards: Discord posts (the webhooks in
  `/etc/monkey-deploy.env`), the map, the staff page and the website's status. The staff page (over Tailscale) and the
  status can come back at home from the release after v3.6.0, which has their scripts: monkey-smp-server,
  docs/STAFF-HOME.md and docs/LIVE.md, "The website's status at home". Then `move.sh players`.

The lost disk held keys, so take back what a stranger could use: the VPS's two old deploy keys on GitHub (Settings >
Deploy keys, in both repositories), the R2 token in Cloudflare, and old webhooks in Discord. Then delete the DNS
records under "When the VPS can be cancelled", point 4.

### When the VPS can be cancelled

All of these, in this order:

1. `move.sh last-copy` ended with "Every file on the VPS is on this machine, byte for byte".
2. `move.sh check` says "All good" a day after the switch, with one restart of the machine in between.
3. A player on another network has joined Monkey SMP by its usual Java address. (Bedrock can't join Season I, which
   is modded. Season 1, the relaunch, opens to it: test it in the closed beta, "Bedrock and Season 1" below.)
4. No DNS record points at the VPS any more. Its address goes to another customer afterwards, and whoever gets
   it would answer for our names. In the `lscaturchio.xyz` zone (Vercel) those are the A records `play`,
   `map`, `staff`, `yt`, `tt`, `list`, `find` and `rd` under `monkeysmp`, and the SRV records that lead to them.

### How players reach Minecraft at home

Through playit.gg. Its agent runs next to the server and connects outwards, so no router needs a change, the
house's address stays hidden, and players use the same address whatever network the machine is on.

1. Make a playit.gg account and a new Docker agent there. Run `move.sh players` and paste the agent's secret key.
2. On playit.gg add a "Minecraft Java" tunnel to that agent, to `127.0.0.1:25565`, and join the address it shows.
3. Point the SRV records (`_minecraft._tcp.monkeysmp` and the same under `yt`, `tt`, `list`, `find`, `rd`) at
   the Java tunnel's host name and port. Java players keep typing `monkeysmp.lscaturchio.xyz`. Joins can't be
   counted per address any more: the server sees playit.gg's name for all of them.

#### Bedrock and Season 1

Two more things once the relaunch build (Paper) runs, in the closed beta before launch. Neither has been tried yet:

- **Bedrock tunnel.** Bedrock clients stopped using plain UDP (RakNet) in October 2026, so a custom UDP tunnel is no use.
  Follow playit.gg's guide for Geyser: a "Minecraft Bedrock (NetherNet)" tunnel, playit 1.1.0 or newer, and the
  settings it shows under "Configuration help" pasted into `server/plugins/Geyser-Spigot/config.yml` (one is a
  private token, so not in git or chat). Bedrock reads no SRV records, so those players type the tunnel's own
  address, with port 19132.
- **Players' own addresses.** Through a tunnel every player seems to come from the same address, and LifeStealZ's
  `antiAlt` then lets no kill move a heart. Turn on "Proxy Protocol", version 2, on the Java tunnel and
  `proxies.proxy-protocol` in `server/config/paper-global.yml` at the same moment: with only one of the two,
  nobody can join. Geyser may need `use-proxy-protocol` for its own connection to the server. Until this works, never use
  `ban-ip`: it would ban everyone.

The live map, the staff page and the website's "players online" were served from the VPS's public address. They
stop with it: a home machine would need another tunnel for them.

### Living on a home machine

- **Restarts.** Docker, the bot, Minecraft and playit.gg all start with the machine. With an encrypted disk
  (Omarchy's default) nothing starts until someone types the disk password, after a power cut too.
- **Sleep.** `sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target` keeps the
  machine from sleeping. `unmask` with the same names turns it back.
- **Memory.** Minecraft takes `MEMORY_GB` (10) and the bot at most 512 MB. The Claude Code jobs on the same
  machine may use up to 24 GB and 8 threads, so on a machine with less than about 40 GB, lower one of the two.
- **Trust.** The game server is reachable by strangers and now shares a machine with everything else the owner
  has on it. It runs in a container, but the `monkey` user its timers run as may use Docker, which is as good
  as root. Keep the server and its plugins updated.
- **No internet, no power, no bot.** There is no second machine. #mod-log can't warn about it either, because
  the alert comes from the same machine.

### Taking it on the road

Before the machine is unplugged:

```bash
sudo systemctl start monkey-backup front-desk-backup                    # one more backup off this machine
sudo docker stop -t 150 monkey-smp-monkey-1 front-desk playit           # Minecraft saves first; they stay stopped
sudo sh -c 'cd / && tar -czf "$1/servers.tar.gz" srv/front-desk srv/spotifyforge srv/monkey etc/front-desk-backup etc/monkey-*.env etc/playit' - /run/media/$USER/NAME-OF-DISK
systemctl poweroff
```

The third line puts everything on a USB disk (use its real name). It holds the tokens and passwords, so use an
encrypted disk and carry it apart from the machine. At the other end, on any network that has internet:

```bash
sudo docker start front-desk monkey-smp-monkey-1 playit
~/front-desk-move/deploy/home/move.sh check
```

No address changes, so players and DNS need nothing.

## The Monkey SMP bot

Monkey SMP is moving to its own Discord server with its own bot: the same image as Front Desk, a
second Discord application, its own database and only the modules in `LOADED_MODULES`
(`server/smp.env.example`). It runs on the Minecraft host, because the chat bridge reads the
server's log file from disk.

1. On the Minecraft host, check out this repo, copy `server/smp.env.example` to `server/smp.env`
   (root's, mode 600) and fill it in: the new application's token, the new server's ID and the RCON
   password.
2. In the repo root's `.env`, set `SMP_MINECRAFT_LOGS` to the Minecraft server's `logs` folder.
3. `docker compose --profile smp up -d --build` starts it as `monkey-smp-bot`. Plain
   `docker compose up -d` never starts it, and Front Desk's `bot` service is unchanged.
4. `docker compose --profile smp run --rm smp python main.py --invite` prints its invite link.

It shares the host's network (`network_mode: host`) so RCON stays on `127.0.0.1` and is never
published. Linked Minecraft names and playtime move by copying the `realms_links`,
`realms_playtime`, `monkey_claims`, `monkey_held` and `monkey_nudges` rows from Front Desk's
database into this one while both bots are stopped. On move day, Front Desk drops the Monkey SMP
modules with `PARKED_MODULES` in its own `server/.env`.

## Which option?

| | A. Harden the PC | B. Small VPS | C. Pi or mini PC at home |
|---|---|---|---|
| Cost | free | about $4 to $6 a month | $60 to $150 once, then pennies of power |
| Survives a PC shutdown or Windows update | restarts by itself afterwards | yes | yes |
| Survives a home power cut | no (back when power returns) | yes | no (back when power returns) |
| Survives a home internet outage | no | yes | no |
| Setup effort | 20 minutes | about an hour | about an hour, plus buying hardware |
| Ongoing work | none | `git pull` and one command to update | same as B |

- Do **A today** whatever else you choose. It is free and removes the common causes of a long outage.
- Choose **B** if the goal is "the bot is up even when the house is not". This is the recommended end state.
- Choose **C** if you would rather own the box than rent one. It fixes "the PC was off", not power or internet.

B and C use the same `Dockerfile` and `docker-compose.yml` from the repo root. The steps are the
same after "get a Linux box".

**The one rule for B and C: never run two bots.** Two machines with the same token both answer
every click, and coins and posts double up. The lock file only protects one machine from itself.
Stop and disable the Windows tasks *before* the new host starts (cut-over checklist below).

---

## A. Keep the PC, make it resilient

The "Front Desk bot" task already starts at boot without anyone signing in, so **Windows
auto-login is not needed**. What is needed is a PC that turns itself back on and never sleeps.

1. **BIOS: power on after a power cut.** Reboot, press Del or F2 for the BIOS setup, and find
   "Restore on AC Power Loss" (also called "AC Back", "After Power Loss" or "AC Recovery";
   usually under Advanced, Power or APM). Set it to **Power On**. Save and exit.
2. **Never sleep or hibernate.** In an *elevated* PowerShell (right-click, Run as administrator):

   ```powershell
   powercfg /change standby-timeout-ac 0      # never sleep on mains power
   powercfg /change hibernate-timeout-ac 0    # never hibernate on mains power
   powercfg /hibernate off                    # no hibernation at all (also turns off Fast Startup)
   powercfg /change disk-timeout-ac 0         # optional: never spin the disks down
   ```

   The monitor may still turn off; that does not affect the bot. Check with `powercfg /query` or
   Settings → System → Power.
3. **Windows Update active hours.** Settings → Windows Update → Advanced options → Active hours:
   set them by hand to the hours the server is busiest (for example 10:00 to 03:00; the window can
   be up to 18 hours). Updates then restart the PC in the quiet hours, and the bot comes back by
   itself a minute or two after the restart.
4. **Check both tasks.** In PowerShell:

   ```powershell
   Get-ScheduledTask 'Front Desk bot', 'Front Desk watchdog' | Select-Object TaskName, State
   python server\watchdog.py --check
   ```

   Both tasks should be `Ready` or `Running`. The watchdog restarts a hung or crashed bot within
   about 10 minutes and alerts 📋・mod-log. It runs on the same PC, so it cannot help while the PC
   itself is off: that is what steps 1 to 3 are for.
5. **Test it once.** Restart the PC and do not sign in. Within a few minutes Front Desk should be
   online and 📋・mod-log should show the "back online" note. Then switch the PC off at the wall for
   ten seconds and back on: it should boot by itself.

Optional: a small UPS (battery backup) rides out short power cuts.

---

## B. A small always-on VPS

### What to rent

Any provider's smallest Linux server is enough (Hetzner, DigitalOcean, Vultr, Akamai/Linode and
similar all have one around $4 to $6 a month).

| | Enough |
|---|---|
| CPU | 1 shared vCPU (x86 or ARM) |
| Memory | 1 GB. The bot is capped at 512 MB and uses far less; the rest is for Linux and for building the image |
| Disk | 10 GB or more (the image is about 190 MB; the database is a few MB) |
| System | Ubuntu 24.04 LTS or Debian 12 |
| Region | anything; the bot keeps Pacific time itself |
| Firewall | allow SSH (port 22) in, nothing else. The bot needs no incoming ports |

Sign in with an SSH key, not a password, if the provider offers the choice.

### Set up the server (the bot does not start yet)

On the VPS, over SSH:

```bash
curl -fsSL https://get.docker.com | sh          # Docker's official installer; includes "docker compose"
git clone <this repository's URL> front-desk
cd front-desk
docker compose build                             # about a minute
```

If you are not signed in as root, either put `sudo` in front of every `docker` command or run
`sudo usermod -aG docker $USER` once and sign in again.

From the PC, in PowerShell in the repo folder, copy the secrets file (it is never in git and never
in the image):

```powershell
scp server\.env USER@SERVER-IP:front-desk/server/.env
```

Back on the VPS: `chmod 600 server/.env`.

### Cut-over checklist

Pick a quiet hour. The bot is offline for about five minutes.

1. **PC: stop the bot and keep it stopped.** Elevated PowerShell:

   ```powershell
   Disable-ScheduledTask 'Front Desk watchdog'
   Stop-ScheduledTask 'Front Desk bot'
   Disable-ScheduledTask 'Front Desk bot'
   Get-ScheduledTask 'Front Desk bot', 'Front Desk watchdog' | Select-Object TaskName, State
   ```

   Both must say `Disabled`, and Front Desk must show as offline in Discord before you go on.
2. **PC: pack the data** (after the stop, so nothing is missed). In the repo folder:

   ```powershell
   server\.venv\Scripts\python server\migrate_host.py pack            # shows what it would do
   server\.venv\Scripts\python server\migrate_host.py pack --apply    # writes bot\data\migrate\front-desk-migrate-....tar.gz
   scp bot\data\migrate\front-desk-migrate-*.tar.gz USER@SERVER-IP:front-desk/migrate.tar.gz
   ```

   The archive holds a checked copy of the database and a manifest. It never contains `.env`,
   logs or the lock file. It does contain member data: do not put it in git, chat or cloud drives.
3. **VPS: unpack it.** In `~/front-desk`:

   ```bash
   docker compose run --rm -v "$PWD/migrate.tar.gz:/tmp/migrate.tar.gz:ro" bot \
     python /app/server/migrate_host.py unpack /tmp/migrate.tar.gz            # checks only
   docker compose run --rm -v "$PWD/migrate.tar.gz:/tmp/migrate.tar.gz:ro" bot \
     python /app/server/migrate_host.py unpack /tmp/migrate.tar.gz --apply
   ```

   The first command must print `Archive OK` with the same schema version the pack step printed.
4. **VPS: start the bot.**

   ```bash
   docker compose up -d
   docker compose logs -f --tail 50      # wait for "logged in as"; Ctrl+C stops watching, not the bot
   ```
5. **Check.** In Discord: Front Desk is online, 📋・mod-log has the "back online" note, `/status`
   answers and `/balance` shows your coins. On the VPS, `docker compose ps` says `healthy` after
   about three minutes.
6. **Clean up.** `rm migrate.tar.gz` on the VPS and delete `bot\data\migrate\` on the PC. Leave the
   PC's `bot\data\front_desk.db` alone for a week: it is the rollback copy.
7. **Set up off-box backups** (below), then test a reboot: `sudo reboot`, wait two minutes, and
   the bot should be back without you doing anything.

### Rolling back to the PC

- **The new host never worked:** on the VPS `docker compose down`. On the PC (elevated PowerShell)
  `Enable-ScheduledTask 'Front Desk bot'; Start-ScheduledTask 'Front Desk bot'; Enable-ScheduledTask 'Front Desk watchdog'`.
  The PC's database was never touched, so nothing is lost.
- **The new host ran for a while** (members earned coins there): bring the data back first.

  ```bash
  # VPS
  docker compose stop
  docker compose run --rm bot python /app/server/migrate_host.py pack --apply
  docker compose cp bot:/app/bot/data/migrate ./migrate
  ```

  ```powershell
  # PC, in the repo folder
  scp USER@SERVER-IP:front-desk/migrate/front-desk-migrate-*.tar.gz .
  server\.venv\Scripts\python server\migrate_host.py unpack (Get-Item front-desk-migrate-*.tar.gz) --apply --force
  ```

  `--force` renames the PC's old database to `front_desk.db.before-migrate-...` instead of
  deleting it. Then enable and start the tasks as above. Leave the VPS stopped
  (`docker compose down`) so it cannot come back after a reboot.

### Day to day on Linux

| Situation | Do this (in `~/front-desk`) |
|---|---|
| Is it up? | `docker compose ps` (`healthy` = heartbeat under 3 minutes old) |
| Read the log | `docker compose logs --tail 100` |
| Restart | `docker compose restart` |
| Update to the latest code | `git pull && docker compose up -d --build` |
| Stop on purpose | `docker compose down` (data is kept in the `front-desk-data` volume) |
| Run a script inside | `docker compose exec bot python /app/server/migrate_host.py pack` |
| Restore a nightly backup | `docker compose stop`, then `docker compose run --rm bot sh -c 'cp data/front_desk.db data/front_desk.db.bad && cp data/backups/front_desk-YYYY-MM-DD.db data/front_desk.db && rm -f data/front_desk.db-wal data/front_desk.db-shm'`, then `docker compose start` |

Never run `docker compose down -v` or `docker volume rm`: `-v` deletes the database.

### What replaces the Windows task and the watchdog

| On the PC | On Linux |
|---|---|
| Task "Front Desk bot" (start at boot, restart on crash) | `restart: unless-stopped` in `docker-compose.yml`; Docker itself starts at boot |
| `bot.lock` (one copy per machine) | unchanged, inside the data volume |
| Task "Front Desk watchdog": restart when the heartbeat is 10 minutes old, at most 3 times an hour | `bot/run_container.sh` does the same inside the container: it stops a bot whose heartbeat is 10 minutes old and Docker starts a fresh one, at most 3 times an hour |
| `watchdog.py --check` | `docker compose ps`: the health check reads `bot/data/heartbeat` and reports `unhealthy` when it is older than 3 minutes |
| Watchdog alert in 📋・mod-log while the bot is down | `server/watchdog.py --alert-only` from a host timer (`deploy/vps/`; on another box, a cron line does the same). The bot also posts its own "back online" note after every restart |
| `watchdog.py --pause` before stopping on purpose | not needed: `docker compose down` or `stop` stays stopped |
| Task "Front Desk site data" | `front-desk-site-data.timer` (`deploy/vps/`) |
| Backups in `D:\Backups\front-desk` | the same nightly 04:00 backup, 14 kept, lands in `backups/` inside the data volume (`BACKUP_DIR` in `server/.env` can name another absolute folder the bot can write) |

### Off-box backups

The live host has its own way of doing this ("Off-site backups" above); this is for any other box.
The nightly backups sit on the same disk as the database. If the VPS is deleted, both are gone.
Copy them somewhere else once a day. Run `crontab -e` on the VPS and add one line (cron uses the
server's clock, normally UTC; 13:00 UTC is after the 04:00 Pacific backup all year):

```cron
0 13 * * * cd $HOME/front-desk && docker compose cp bot:/app/bot/data/backups . && rclone copy backups REMOTE:front-desk-backups >> $HOME/front-desk-backup.log 2>&1
```

Replace the `rclone copy ...` part with whatever you have: `rclone` to a cloud drive you already
pay for, or `scp -r backups USER@OTHER-MACHINE:front-desk-backups`. The files are full copies of
the database, so the destination must be private. Once a month, open the destination and check
that yesterday's file is there.

---

## C. A Raspberry Pi or mini PC at home

Same container, your own hardware.

- **Raspberry Pi:** a Pi 4 or 5 with 2 GB or more, running the **64-bit** Raspberry Pi OS Lite.
  Boot from an SSD or a good "endurance" SD card. A Pi powers on by itself when power returns.
- **Mini PC:** any used x86 box with 4 GB of memory, with Debian 12 or Ubuntu Server 24.04. Set
  the same BIOS option as in A.1 ("Restore on AC Power Loss: Power On").
- Use a network cable rather than Wi-Fi if you can.

Then follow section B from "Set up the server" onwards, with the Pi in place of the VPS
(`scp ... USER@PI-ADDRESS:...`). The cut-over checklist, rollback, daily commands and backup cron
line are identical. For off-box backups, the PC's `D:\Backups` is a fine destination: on the PC,
a daily scheduled `scp -r USER@PI-ADDRESS:front-desk/backups D:\Backups\front-desk-pi` after the
Pi's cron line has run.

The first `docker compose build` takes a few minutes on a Pi.

---

## What stays on the PC after moving (B or C)

Nothing, unless you use one of the two features below. The bot, its database, its backups and
its restart logic all live on the new host.

- **Monkey SMP (Minecraft bridge).** The bot talks to the Minecraft server over RCON, which only
  accepts localhost or a private-network address, and reads the Minecraft server's log file from
  disk (`MONKEY_LOG_PATH`). After a move to a VPS neither is reachable. Leave the five `MONKEY_*` (or old `REALMS_*`)
  lines out of the new `server/.env` (the bridge then stays off and says so), or run the bot on a
  machine on the same network as the Minecraft server and accept that Minecraft-to-Discord chat
  needs the log file mounted into the container.
- **Live site data.** `server/publish_site_data.py` reads `bot/data/site/stats.json` from the
  bot's data folder and pushes with git. On the new host that file is inside the
  `front-desk-data` volume, and the host needs git plus push access to the repo. Until you set
  that up there (a cron line that copies the file out and runs the script with `--file`), the
  landing page hides its live section by itself after 48 hours. Disable the PC's publishing task.

Clipcast needs nothing extra: it downloads each clip into `bot/data/clipcast` (inside the data
volume, up to 200 MB a clip, deleted after the upload). The site functions (ban appeals, Linked
Roles) run on Vercel and do not move with the bot; `APPEAL_SECRET` must stay the same in the new
`server/.env`.

- Keep both Windows tasks **disabled** for a week as the rollback path, then remove them
  (`Unregister-ScheduledTask 'Front Desk bot'`, same for the watchdog). Do not re-run
  `server\install_watchdog.ps1`: it would switch the watchdog back on.
- The old `bot\data\front_desk.db` and `D:\Backups\front-desk` go stale from the moment of the
  cut-over. Delete them once you are sure you will not roll back.
- The repo itself is still useful on the PC for development and tests. The setup scripts
  (`server\*.py --apply`) talk to Discord directly and are safe to run from any machine that has
  `server\.env`. Running `bot\main.py` or `bot\run_bot.bat` there is **not** safe while the other
  host is up: that would be a second bot.
