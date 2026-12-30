# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Monkey SMP Season 1 closed beta: a plain @Beta Tester role and a private 🧪・smp-beta channel at the
  end of `04 · monkey smp` (testers and staff only), with a pinned welcome post. `public_mode.py`
  makes both. `docs/MONKEY_SMP_BETA.md` has the announcement, the sign-up questions and the steps,
  including archiving the channel after the beta and hand steps for the Monkey SMP Discord if the
  beta runs there.
- `deploy/home/move.sh` moves everything off the VPS onto the owner's Linux machine (owner, 2026-12-21): a
  checked copy of the whole disk first, then the bot, then Monkey SMP behind playit.gg, with a way back until
  the VPS is cancelled. `deploy/vps/install.sh` now works on Arch. `docs/HOSTING.md` has the steps ("Moving off
  the VPS"), when the VPS can go, and what a home machine changes.
- `move.sh rebuild`, for a VPS that is gone before anything was copied: it sets Front Desk up at home from the newest
  encrypted off-site backup and a new Discord token, and `move.sh rebuild-minecraft` does the same for Monkey SMP from its
  Cloudflare R2 backup. `docs/HOSTING.md`, "When the VPS is already gone", says what the
  backups don't have.

- `smpcalendar`, for the Monkey SMP bot only (parked in Front Desk, in `server/smp.env.example`'s
  `LOADED_MODULES`): it reads the season's published calendar (Season 1's `.ics` in the public
  monkey-smp-server repo, or `SMP_CALENDAR_URL`) every 30 minutes and puts each event in Discord's
  Events list a week ahead, with one line in announcements and no pings, so the Saturday events are
  announced without anyone posting them (owner, 2026-12-14). A later move, rename or CANCELLED in
  the calendar edits or cancels the Discord event. `SMP_CALENDAR=off` stops it.

### Changed

- The weekly bump thanks no longer pays coins. Disboard's guidelines say "You may not reward or force
  users to do actions in DISBOARD", and a listing that breaks them can be removed. The week's top 3
  bumpers are still thanked in 🤖・bot-commands, and `/vote` says there is no prize and why. A test pins it.
- The Monkey SMP channels' pinned posts and topics (rules, FAQ, commands, founding roster, the forum,
  the chat channel) and the welcome post's Minecraft line describe Season 1, the free relaunch, from
  the SMP repo's docs/relaunch: Java and Bedrock, no mods, claims with a golden shovel, hearts, and
  28 rules with the full rulebook at https://playmonkeysmp.com/guide/rules. They no longer send anyone
  to the old website, a pass or a modpack. "Free" is tied to Season 1, and Season I's founding roster
  is marked closed. A test pins it.
- The server's own art takes the look of the owner's site (owner, 2026-12-22): one pale line on dark
  green. The icon and the three bot avatars keep their marks and sit at a round table with one open
  seat. The banner and link preview seat every game at that table with its own seal, a one-stroke
  drawing of the game's name, and the last seat is yours. All 20 emoji are redrawn as line drawings,
  with the words in Lorenzo Hand, so `make_emoji.py` no longer needs Windows. `assets/one_line.py`
  holds the colours, the lettering and the seals. Discord shows none of it until it is uploaded.
- Front Desk's Monkey SMP replies and status panel no longer send members to a paid pass at the
  old website, which is gone. They now say how to join is at https://playmonkeysmp.com
  (`R.JOIN_URL`) and that Season 1 opens on 30 January 2027 with nothing to pay (`R.SEASON_1`), since
  Season I runs on passes until 23 January. README and the setup guide match.
- The site says joining is instant (the FAQ, the first screen and `llms.txt`): the server joins as
  Invite Only instead of Apply to Join (set 2026-12-22), so people from the listings never wait on a mod.
  A test keeps "a mod approves new members" off the page.
- The server's L and Front Desk's bell are redrawn as a pair (owner, 2026-12-22: he likes the style
  but the bell and the L looked cheap). Each is one pen line: the L follows the L in his signature,
  and the bell is written with the same loops. The night paper, the green and the ring stay, and the
  ring is a little easier to see. The new marks are in the site's plate, tab icon and link preview,
  the listing images, the `:frontdesk:` emoji and the files to upload as the server icon and the
  bot's avatar. Small places get a heavier cut of the same line. `assets/marks.py` draws them all,
  and the L no longer needs a Windows font. Discord shows the new icon, avatar and emoji only once
  they are uploaded.
- The weekly auto game night moves to the one fixed night and runs without a host (owner,
  2026-12-14: he won't be there to run things). Front Desk makes a Saturday 17:00 event in the
  Lobby on Thursday at 12:00, for the week's most-played game, and it is on unless
  `AUTO_GAMENIGHT=off` (it was Friday 21:00 and off unless switched on). The site's week strip and
  `docs/LISTING.md` say so instead of promising the owner in voice, and the long listing text
  gives Monkey SMP one line with its own site, since it is moving to its own Discord.
- Site: Node is pinned to 24.x (`engines.node` in `site/package.json`, which Vercel follows, and
  `setup-node` in both site CI jobs), and Next.js moves from 16.4.3 to 16.4.6 with
  `eslint-config-next`. `next build` on 16.4.3 stops with a `SecurityFatalError` for a known
  vulnerability; 16.4.6 builds.
- Site: every heading and the brand name are set in Lorenzo Hand, the owner's own print
  handwriting (owner, 2026-11-18). The face is `site/src/fonts/LorenzoHand-Bold.woff2`,
  self-hosted by next/font like the other three, so the CSP is unchanged; Fraunces stays behind it
  for any glyph the hand lacks.
- The server's surface is cut to fit about ten active people (owner, 2026-11-17): 49 public
  channels and 10 voice rooms become 26 and 4. `layout.RETIRED_CHANNELS` lists the sixteen
  channels that go (six voice rooms, the six whose bot modules are parked, and art, code, fashion
  and chess), and `layout.GAME_CHANNELS` names the games that keep a channel (Minecraft); the other
  seven keep their role, their "What do you play?" answer and their squad tag, and talk in
  `#gaming`. `public_mode.py` gained `retire_channels`, which takes each channel off Onboarding and
  moves it into the staff-only archive. Nothing is deleted. Onboarding starts a newcomer with 11
  channels instead of 18, one of them Monkey SMP's; the Minecraft answer and a "Monkey SMP" opt-in
  answer open the other five. Nothing changes on Discord until the owner runs the scripts with
  `--apply`.
- Four more bot modules are parked: houses, clips (the clip-of-the-week poll), vibes (chat
  revival, member of the month, join anniversaries, booster thanks) and game news. Friday's auto
  game night, Sunday's weekly MVP and the monthly Town Hall are off unless `AUTO_GAMENIGHT=on`,
  `WEEKLY_MVP=on` or `TOWNHALL_TIME` is set in `server/.env`. `/gamenight` and full-squad pings
  now always point at the Lobby, and a game without its own channel is announced in `#gaming`.
  The weekly bump thanks and finished seasonal quests are posted in `#bot-commands`, since
  `#games` is one of the retired channels.
- The site and `docs/LISTING.md` no longer promise parked features (houses, `/word guess`, the
  monthly bracket, Friday's game night, `/partner apply`) and name the one fixed night: Saturdays
  from 5 PM Pacific in the Lobby. `bot/tests/test_parked.py` now fails when the site, the listing
  or the text `server/layout.py` puts in Discord names a slash command of a parked module.
- The landing page's masthead is written in as the page opens: the pen writes the promise along its
  lines and rules the plate in from the left (CSS only, nothing waits on JavaScript, off under
  reduced motion). The live counts fade in with a ping, a theme change is ruled in from the left,
  and FAQ answers open to their own height.
- PRIVACY.md now lists everything Front Desk stores, including birthdays, moderation cases,
  reminders, AFK notes, help tickets, staff applications, matchmaking, factions and Tebex pass
  cancellations, says how long records are kept, and says that a full deletion is done by the
  owner by hand. `bot/tests/test_privacy_policy.py` fails for any new table the policy does not
  cover. A reminder is now deleted once delivered or cancelled instead of being kept; a migration
  drops the old ones.
- The permission self-check also reports Administrator on Front Desk's role (it needs only what
  `main.py --invite` asks for) and any Administrator role sitting below a role with Manage Roles but
  not Administrator, since a bot holding that role could hand Administrator to anyone.
- Thirteen bot modules are parked: still in the repo with their data, but not loaded, so their
  commands, buttons and scheduled posts are off (`PARKED` in `bot/main.py`). They are the ones a
  member has to start and nobody had used by 2026-11-09: games (`/slots`, `/blackjack`, `/trivia`,
  `/predict`), tournaments, creators, partners, weekly challenges, the word game, matchmaking,
  staff applications, Steam links, `/catchup`, supporter, the forums module and clipcast.
  `PARKED_MODULES` in `server/.env` replaces the list without a code change. The bot's status
  line and the seasonal daily quest no longer name a parked module.
- Monkey SMP rule 25 now says the world border is 5000 x 5000, matching release 3.1.0.
- SpotifyForge's two VPS jobs now post to #mod-log when they start failing and when they work
  again (`deploy/vps/front-desk-spotify-alert.sh`). After the PC's C: wipe nothing else would notice.
- SpotifyForge's weekly playlist maintenance moved from the owner's PC to the VPS
  (`front-desk-spotify-weekly.timer`, `deploy/vps/spotify-history/weekly.sh`). It and the hourly
  listening-log job now take one lock, because they share a Spotify grant.
- The field notes' Heard section is back on the VPS: `deploy/vps/spotify-history` runs SpotifyForge's
  `history sync` hourly in its own container (`front-desk-spotify-history.timer`), and the bot reads
  the log through a read-only mount (`FRONT_DESK_SPOTIFY`). The Spotify login stays out of its reach.
- Front Desk moved from the owner's PC to the VPS (`docs/HOSTING.md`, "The live VPS"): Docker with a
  restart policy, `deploy/vps/` for the install script and the systemd timers that replace the Windows
  watchdog and site-data tasks. `docker-compose.yml` takes its data path from `FRONT_DESK_DATA`.
  PRIVACY.md now says where the data is kept. The field notes' Heard section is off until the
  SpotifyForge log has a home the VPS can read.

### Added

- Claude Code setup: `.claude/settings.json` loads the owner's plugins (gr8monk3ys/skills),
  CLAUDE.md says when to use them, and `scripts/verify` is the fast check a session must pass
  before it can finish (Ruff, both pytest suites and the site's checks, without the Docker
  image, `next build` or the browser checks).
- Off-site database backups on the VPS (`front-desk-backup.timer`, `docs/HOSTING.md`, "Off-site backups"): once a
  day an `age`-encrypted copy goes to a private GitHub repository, newest 14 kept. The VPS holds only the
  public key. PRIVACY.md now says so.
- `server/watchdog.py --alert-only`: the same heartbeat alerts without a scheduled task to manage.
- Faction recruitment board and referrals (migration 27, after #54's migration 26, adds
  `faction_recruit`, `recruit_requests`, `smp_seekers`, `referral_codes` and `referral_claims`):
  - `/faction pitch`, `/faction recruit on|off`: one board post per approved faction (pitch, playstyle
    tags, timezone, status) with a Request to join button that DMs the leader. `/faction lfg on|off`
    and `/faction seekers` for solo players and leaders. Off unless `RECRUIT_FORUM` names a forum.
  - `/referral` and the Kindred Band: a personal code read from Tebex's `payment.completed` (a checkout
    custom variable, or creator codes with `REFERRAL_CREATOR_CODES=on`) gives both players a wardrobe
    helm and the referrer one `rw.invites`; refunds and chargebacks post the undo commands. Off unless
    `REFERRALS=on`; delivery is a staff post unless `REFERRAL_GRANT=rcon`
    (`docs/TEBEX_WEBHOOK.md`, "Referrals").
- Monkey SMP nudges (migration 26 adds `monkey_nudges`): `/smp nudges on|off`. A linked member who
  opted in and hasn't been in the bridge's player-list poll for 7 days gets one DM with what happened
  since and how to hop back in; one per lapse, and a refused DM is recorded and not retried. Off
  unless `SMP_NUDGES=on`.
- Monkey SMP retention tools (migration 25 adds `factions` and `tebex_webhooks`):
  - `/faction register` and `/faction charter`: the faction sign-up form from the SMP's SEASONS.md,
    one post per faction in #smp-forum tagged Faction, approved or rejected by staff with buttons.
    `FACTIONS_FORUM`, `FACTIONS_RESERVED` and `FACTIONS_SEASON` are optional.
  - Tebex "pass ending" alerts: a signed-webhook receiver for
    `recurring-payment.cancellation.requested` that posts in #mod. Off unless
    `TEBEX_WEBHOOK_SECRET` is set (`docs/TEBEX_WEBHOOK.md`).
  - `/botm award` (staff): moves the Base of the Month role to this month's builders and announces it
    in #monkey-smp; makes the role when it is missing and never moves roles.

### Fixed

- Site: Monkey SMP is described as the server that opens with Season 1 (free, Java and Bedrock, no
  mods) and links to playmonkeysmp.com. The page still sold the retired modded server: a pass,
  factions of up to four, Java only, at the old address.
- Anti-raid counts distinct accounts, not joins: one young account joining and leaving four times
  in a minute no longer raises the verification level and pauses invites. Accounts that set off a
  raid count single, not double, for 24 hours: the same few young alts can't close the server
  again as soon as the lockdown lifts, and eight of them coming back together still does.
- `/purge` refuses the 📋・mod-log and 🔒・appeals channels and the threads under them, so a moderator
  can't wipe the case log, the appeal review cards or the staff discussion on an appeal.
- Monkey SMP: `/smp link` no longer takes a Minecraft name on the member's word. It gives a one-time
  code, and the link counts only once that player says the code in the game's chat (the bridge
  reads it in the server log, so self-linking needs `MONKEY_LOG_PATH`). Until then the claim holds
  no name, relays no chat and earns no playtime or `/smp top` place, and it lapses after 24 hours.
  So a member can no longer take a name its player never agreed to: to squat it for its playtime
  coins and ranking. A banned member's linked name is now held for them until the ban is lifted (also
  when the ban happened while the bot was off, or up to 14 days after they left), and a departed
  member's for an hour or to the end of a timeout they left with, so the name can't be taken over
  after the ban or leave, with the player proving it for someone else, to carry that player's chat
  back into Discord. A player who hands the name to a friend before the ban is a moderation matter:
  the proof shows that the player agreed, not who the linker is, and `/smp remove` alone lets the
  friend link it again, so mods time out or ban the friend (no chat comes through a member who
  can't post, and a ban holds the name). `/smp unlink` with only a claim now says it cancelled
  the claim. The half-hourly sweep asks Discord whether a member who left while the bot was off was
  banned (Ban Members; without it they count as having left). Every link made
  before this was kept as it was
  (new `monkey_claims` and `monkey_held` tables; existing `monkey_links` rows are untouched).
  `/smp adopt` still links a name for a member, and now overrides a hold; `/smp remove` still
  forgets one.
- The Recruiter role, `/recruiters` and the recruiter achievement only count invited accounts that
  were at least 30 days old when they joined, the rule the invite contest already used, so three
  fresh alts no longer earn the role.
- A Tebex webhook request whose `X-Signature` header holds non-ASCII characters gets a 401 instead
  of a 500 with an error in the log (which could trip the health alert in #mod-log).
- A slash-command reply in the appeals channel (it carries a webhook id too) is no longer deleted
  and reported as a forged appeal.
- `polish_server.py` sets up Onboarding only while it is off and has no questions, so re-running it
  (for the media lock, say) no longer replaces the questions and default channels set by
  `focus_mode.py` or `public_mode.py`.
- Temp voice channel names go through the text filter, since AutoMod never sees channel names:
  `/squad name` refuses invites, links and blocked words; an automatic name from a game that fails
  falls back to "🎮 <display name>'s squad", and one from a display name that fails falls back to
  "🎮 Someone's squad".
- `/squad invite` no longer pings or re-adds someone who can already join, an owner can invite
  one person every 15 seconds, and a member is pinged at most once per channel every 10 minutes
  (a kick and re-invite still lets them in, without a new ping), so it can't be looped to
  ping-spam a member.

### Changed

- The Minecraft bridge drops the server's old name, The Realms: the module is `monkey`
  (`cogs/monkey.py`, `logic/monkey.py`, cog `MonkeySmp`), its settings are `MONKEY_ADDRESS`,
  `MONKEY_RCON_HOST`, `MONKEY_RCON_PORT`, `MONKEY_RCON_PASSWORD` and `MONKEY_LOG_PATH` (the old
  `REALMS_*` names still work when a new one is unset), and migration 24 renames its tables to
  `monkey_links` and `monkey_playtime` and the status panel's meta key to `monkey:panel`, so links,
  playtime and the pinned panel carry over. The playtime ledger reason and refs keep `realms`, so
  past payouts still count and nothing is paid twice. The `/smp` commands are unchanged.
- Monkey SMP has its own category, `04 · monkey smp`, right after `03 · games`: #smp-rules,
  #smp-faq, a new read-only #smp-commands (a pinned list of the player commands, in game and
  `/smp`), #monkey-smp, #founding-roster and #smp-forum. The categories after it are renumbered
  (`05 · off topic`, `06 · voice`, `07 · squad`). `public_mode.py` renames categories by their
  "was" names, makes the new category with the games category's permissions, and moves the SMP
  channels in, keeping their permissions. Temp voice and matchmaking find the voice category
  under its old name too, so restart Front Desk before applying. Picking Minecraft in
  Onboarding also opens #smp-commands.
- The landing page is a Next.js app on the lscaturchio.xyz stack (Next.js 16, App Router,
  TypeScript, Tailwind v4, next-themes, bun, Vitest, Playwright), at the owner's request of
  2026-10-29; it was static HTML. Same look, copy, behaviour and URLs. The appeal form and Linked
  Roles functions are route handlers with Vitest tests, the CSP is per-request nonce based, fonts
  are served first-party by next/font, the games and rules are generated JSON, and CI builds and
  tests the site with bun. The GitHub Pages mirror is retired (`pages.yml` removed).
- Monkey SMP: `/smp link` only records the Discord-to-Minecraft name pair, for the chat bridge and
  playtime. Front Desk no longer whitelists or un-whitelists anyone (access is a paid pass staff
  grant by hand or through the store), and its RCON client refuses every command but `list` and
  `tellraw`. The 14-days-in-the-server wait is gone; the 30-day account age stays. `/smp unlink`,
  leaving and a ban just forget the link. `/smp adopt` stays as a staff link. Link rows still
  waiting on the old whitelist sync are settled on load without sending anything. Replies, the
  status panel, the channel topic, the welcome copy and the site say a link is not access and
  point to the pass and a ticket in #help.

### Added

- CI: GitHub Actions runs ruff and both test suites on every pull request and push to `main`.
- `/catchup` can use a local Ollama model, so summaries need no API key and stay on the bot's machine.
- `docs/ARCHITECTURE.md`, `SECURITY.md`, `CONTRIBUTING.md`, issue and pull request templates.
- `ruff.toml`, `pyrightconfig.json`, `requirements-dev.txt`.
- Houses: three houses (Fern, Kestrel, Otter) that members are sorted into, `/house`, a weekly
  House Cup scored from what the other modules already record, and a trophy each calendar
  quarter; staff `/house-admin move`.
- Welcome Crew (`/crew`): an opt-in role with a bar to join, one batched crew ping for new
  arrivals, and a coin reward when the newcomer answers; staff `/crew-stats`.
- Supporter tier: cosmetic perks for holders of the Supporter role (thank-you, `/profile`
  flair, a private lounge, a small monthly stipend), `/support`, staff `/supporter grant/revoke`.
  The role comes from Ko-fi's Discord integration or Server Subscriptions; the bot has no
  payment code.
- Guides and setups forums with a first reaction from the bot and a small one-time reward for
  posts that stay up a day; a Stage channel; `/watchparty`; a monthly Town Hall.
- Clipcast: the week's top clips uploaded to the server's YouTube channel, only with each
  author's consent for that clip (`/clipcast consent`, `/clipcast remove`); staff
  `/clipcast status/skip`. Without YouTube credentials the approved clips are listed for staff.
- The Realms: a bridge to the Minecraft server with a status panel, `/realms link` (whitelist
  over RCON), two-way chat and playtime coins; mods `/realms remove` and `/realms adopt`.
- Wrapped: `/wrapped` year-in-review cards from December 1 to January 15, a server-wide card
  and staff `/wrapped-preview`.
- Live landing page: the bot writes server-wide aggregates (`/sitedata refresh`),
  `server/publish_site_data.py` pushes them to the `site-data` branch, and the page shows
  upcoming events, house standings, top games and weekly totals.
- Ban appeals: `/ban`, an appeal form on the site (`site/appeal/`, `site/api/appeal.js`),
  review cards with Accept and Deny in a staff channel, `/appeals list` and `/appeals code`.
- Linked Roles for verified Steam, Xbox, PlayStation and Epic Games connections
  (`site/api/linked-role/`, `server/register_linked_roles.py`, `docs/LINKED_ROLES.md`).
- Two badges, Welcoming Committee and On the Channel (23 in the catalogue), and a per-year
  Wrapped badge outside it.
- `docs/WAVE9_SETUP.md`: the owner checklist for turning these on.
- `RETIRED_GAMES` in `server/layout.py`: games the server used to list. Retiring a game is
  moving its line there from `GAMES`, and moving it back lists it again. `public_mode.py`
  gained the steps that follow the two lists (game roles and channels, forum tags, the "What
  do you play?" options, archive and restore).
- A "Games list" field in the Monday owner digest (`bot/logic/gamelist.py`): games worth
  adding and worth retiring, from the last 28 days of play. Game names, player counts and
  hours only, never a game fewer than three members played, and it never edits the list.
- `server/focus_mode.py` (`--plan`, dry run by default, `--apply`, `--revert`): cuts the
  Onboarding default channels to a core of nine and puts the other public channels behind one
  optional question, "What else do you want to see?". No permission changes, nothing deleted.
- `tonight` module: one line in general while two or more people are in a public voice
  channel (counts, the shared game and a channel mention, never names), edited in place and
  kept as a record afterwards. `TONIGHT=off` turns it off.
- `smpwatch` module: one line in the Monkey SMP channel when 3 or more players are on,
  mentioning a new opt-in SMP Ping role (on the 🎭・roles panel; `server/public_mode.py --apply`
  creates it). A status ping of the public address every 5 minutes; after a ping, nothing until
  the count has dropped and 4 hours have passed, and nothing from 22:00 to 09:00.
  `SMP_WATCH=off` turns it off.
- `welcomers` module: when someone who joined in the last 14 days joins a public voice channel
  for the first time, one line in general pings a new opt-in Welcomer role (on the 🎭・roles
  panel, Pings; `server/public_mode.py --apply` creates it) and names the channel. Once per
  newcomer, after 30 seconds in the channel, not when a Welcomer or staff member is already
  there, at most one ping per 15 minutes, never in the crew's quiet hours (`CREW_QUIET_HOURS`)
  and never for members with tracking off. "First time" comes from the voice history the stats
  module already keeps.
- A "Newcomers" field in the Monday owner digest (`bot/logic/funnel.py`): for the week and the
  last 28 days, how many joined, left since, picked roles, said something and joined voice; of
  the week before's joiners, how many are still here and how many came back in week 2; and one
  sentence of reading. Counts only. Members with tracking off count as joined and left and in
  nothing else, and the field shows how many recent joiners have tracking off.
- Quiet rooms (`bot/logic/quiet.py`, `bot/quietgate.py`): the question of the day and the
  daily this-or-that poll stop when the last 3 of their kind went unanswered (no vote,
  reaction, thread message or reply). The skipped day is marked done and no question is used
  up. A member message in general lets the next one through, and one goes out anyway after 7
  quiet days. One mod-log line per pause and resume, a "Paused prompts" field in `/status`,
  and `QUIET=off` to post every day again. The chat revival (`vibes`) asks the same gate, but
  its own rule already needs a member message, so the gate never refuses it. State is one
  `meta` value per prompt (`quiet:<kind>`) with no member ids.
- Monkey SMP season channels in `server/layout.py`, after #monkey-smp in `03 · games`: #founding-roster
  (everyone posts, 6 h slow mode, no threads), #smp-rules and #smp-faq (read-only), and the
  #smp-forum forum for factions, recruiting, suggestions, bugs and trading. The "Minecraft" answer
  in "What do you play?" now also opens #monkey-smp, #founding-roster, #smp-forum and #smp-rules
  (`layout.GAME_EXTRA_CHANNELS`; it still gives only @Minecraft, never @SMP Ping), and the
  Minecraft opt-in group lists all five SMP channels.
- Layout: a text channel can set `"no_threads"` (members post, but can't start threads).
  `public_mode.py` creates it with that permission and its slow mode, and only reports (never
  edits) one that was made by hand with other settings. Its new `game_answer_channels` step adds a
  listed game's missing layout channels to that game's existing Onboarding answer, never removing
  a channel or touching its roles.
- `fieldnotes` module: the owner's weekly field notes in a new read-only 📓・field-notes channel
  (`01 · front desk`, a newcomer default): Built (merged pull requests in public GitHub repos),
  Heard (SpotifyForge's listening log), Watched (Letterboxd RSS) and Played (the owner's game
  time), Sundays at 18:00, with a reply thread and one question through quiet rooms
  (`quiet:fieldnotes`). Staff `/fieldnotes preview`. Off until a `FIELD_NOTES_*` setting is set.
- Monkey SMP season posts in `layout.POSTS`: the founding roster's sign-up rules in #founding-roster,
  the condensed Season I rulebook in #smp-rules (rule numbers match the SMP repo's `docs/RULES.md`,
  which is too long for one message, so it links the website's rules) and a short FAQ in #smp-faq.
  `public_mode.py` posts and pins each once and edits it in place when the text changes, as it does
  #rules and #welcome. The posts carry no dates.

### Security

- `/catchup` with the local model budgets the chat log in tokens, so a log of emoji or non-Latin text can no longer overflow the context window and push the system prompt out of it (budgeted at one token per byte, a true upper bound, with the costliest channel name assumed).

### Changed

- Landing page: the rules are generated from the `#rules` embed in `server/layout.py` (`logic.sitegen`,
  with a drift test); a short Monkey SMP section with the Season I date links to its own site; the FAQ
  explains the paid SMP pass, the "Lorenzo's Server" name and what the bot keeps; quieter copy, ink-in
  scroll reveals, a scroll-spy header and a footer Help column (ban appeals, privacy).
- The server is all-ages: the 18+ rule is gone from the rules embed, and the listing copy says so.
- The Minecraft server is now Monkey SMP: `/realms` is `/smp` (`/smp link`, `/smp remove`, `/smp adopt`),
  and the channel is #monkey-smp. The bridge also answers in the old #realms channel until
  `public_mode.py` renames it in place (its new `renamed_channels` step, for any layout channel
  still under a "was" name). Internal names (the cog, `REALMS_*` settings, tables, job keys) are unchanged.
- The emoji pack is redrawn in the Field Notebook style of the server icon: every emoji is a
  night-paper stamp with one mark in pen green, near-white or muted ink, made to read at 22 px
  on both Discord themes (`assets/expressions/contact-sheet.png`). Names are unchanged.
  `expressions.py --replace` (dry run by default) swaps redrawn emoji on the server.
- Requirements are complete and pinned (Pillow and aiohttp were missing); the Docker image installs from them.
- The bot now asks for the Ban Members and Mute Members permissions (`main.py --invite`): Ban
  Members for `/ban` and for lifting a ban when an appeal is accepted, Mute Members for Stage
  events. The owner has to turn both on for the Front Desk role.
- The site's Content-Security-Policy `connect-src` now allows `'self'` (the appeal form posts to
  `/api/appeal`) and `https://raw.githubusercontent.com` (the live data).
- The site sets one short-lived cookie during Linked Roles sign-in (`__Host-fd_linked_role`,
  HttpOnly, 10 minutes, deleted when the member comes back). It had no cookies before.
- The schema is at version 23 (eight new migrations) and the bot loads 47 modules.
- The games list is now Risk of Rain 2, Gears of War, Overwatch, Marvel Rivals, Minecraft,
  Tabletop Simulator, Wardogs and Apex Legends. Fortnite, Valorant, Call of Duty, League of
  Legends, Counter-Strike 2, GTA Online and Roblox are retired: their roles stay (members keep
  them) but are no longer offered, and old squad posts and queue rows that name one still
  show its name.
- `public_mode.py` is no longer purely additive. Its `retire_games` step removes a retired
  game from the "What do you play?" question and moves the game's channel into a staff-only
  `99 · archive` category. It still never deletes anything: messages, roles and forum tags are
  kept, the dry run lists every channel it would hide, and listing the game again moves the
  channel back.
- The chat revival in general (`vibes`) and the new voice line (`tonight`) never both post
  within the same hour.
- The site, `docs/LISTING.md`, the banner images, the server description, the welcome screen
  and the welcome post now describe a small co-op and PvE server that is mostly on in the
  evenings, US Pacific time.
- CI also runs the site function tests (`node --test` in `site/api`).
- `/privacy tracking:off` also deletes a member's Minecraft playtime, forum post records and
  Welcome Crew greetings at once, removes them from the level snapshots and withdraws clipcast
  consent for anything not posted yet. Caps and once-only rewards are counted from the ledger,
  so opting out and back in resets none of them.
- The weekly thanks for Disboard bumpers is now called "Bump thanks" (it was "Supporter
  thanks" before the Supporter tier existed).
- The site footers say "No tracking · No analytics" instead of "No cookies · No trackers",
  since Linked Roles sign-in sets a cookie.
- The permission self-check now also expects Read Message History in general for the
  `engagement` module: quiet rooms re-reads the bot's last prompt and the messages after it.

### Fixed

- The site's privacy-policy link points at `PRIVACY.md` on `main`. It pointed at the deleted
  `front-desk-bot` branch, so it was dead. The bot's Privacy Policy URL in the Discord
  Developer Portal is not in the repo and has to be changed to the same `main` URL by hand.
- Scheduled jobs no longer mark a period done when the server or their channel is missing at
  the scheduled time. The weekly MVP (`stats`), the clip of the week poll (`clips`) and the
  clipcast ask, publish and staff hand-over (`clipcast`) retry on each tick until the next
  period is due. Before, a channel that was missing at that moment lost the week.
- The daily appeal expiry (`appeals`) waits for the server instead of marking the day done,
  and the channel sweep and the expiry now fail independently: a sweep that keeps raising no
  longer stops the expiry from running.
- The monthly auto tournament (`tournaments`) waits for a missing tournaments channel instead
  of skipping the month, until it is too late to open sign-ups.
- The server description comes from the REST API. The gateway's copy of the server never
  carries it, so `/about` showed no description, `public_mode.py` rewrote it on every run
  and `server/snapshot/server.json` recorded it as `null`.
- The permission self-check finds a channel under the old names its cog also uses, so it no
  longer reports the Monkey SMP bridge's channel as missing while it is still called #realms.
  The bridge's old names now come from the channel's `"was"` list in `server/layout.py`.

## [1.0.0] - 2026-10-11

The first tagged state of the repo: everything from the first commit (2026-09-28) through
pull request #21, reconstructed from the git history. Numbers in brackets are pull requests.

### Added

- **Client theme**: the Field Notebook theme for Vencord and BetterDiscord
  (`theme/field-notebook.theme.css`), with night and paper variants.
- **Server as code** (`server/`): `layout.py` as the source of truth for games, roles and
  channels; `setup_server.py` (first build, dry run by default, never deletes);
  `polish_server.py` (Community, Onboarding, welcome screen, AutoMod, media lock behind a
  Verified role, trimming empty channels); `public_mode.py` (additive changes only, safe with
  the bot below the staff roles) [#1]; `snapshot_server.py` for a names-only, sorted config
  snapshot with `--compare` [#1].
- **Emoji and soundboard pack** generated from code (20 emoji, 8 sounds) with
  `expressions.py` to upload them [#1].
- **Front Desk bot** (`bot/`): skeleton with config, SQLite migrations, a single-instance
  lock and windowless start for the scheduled task [#1].
- Squad-up: `/lfg` forum posts with Join, Leave and Close buttons that survive restarts [#1].
- Stats: voice, message-count and game-time recording, `/stats`, `/leaderboard`, weekly MVP
  and the `/privacy` opt-out [#1].
- Growth and community: invite tracking, the Recruiter role, Disboard bump reminders,
  welcome messages after Onboarding, `/report` and a mod log [#1].
- Hall of fame, clip of the week, join-to-create voice channels, `/gamenight` with
  reminders, and weekly free-games posts [#1].
- Economy: wallets and an idempotent ledger (`bot/economy.py`), `/daily`, `/balance`,
  `/give`, `/coinflip`, `/richest`; `/slots`, `/blackjack`, `/trivia`, `/predict`; the coin
  shop, timed perks and monthly seasons [#1].
- Autopilot modules: engagement (question of the day, daily poll, counting, auto game
  night, birthdays), moderation (`/warn`, `/timeout`, `/cases`, `/purge`, auto-escalation,
  anti-spam, anti-raid), operations (daily backup, error alerts, weekly drift check,
  `/status`) and utility (`/remind`, `/afk`, suggestion voting, stat channels, tickets) [#1].
- Privacy policy (`PRIVACY.md`) [#1]; README feature list and runbook [#2]; `CLAUDE.md` [#3].
- Landing page (`site/`), welcome cards, tournaments with brackets and prizes, achievements
  with `/profile` and `/badges`, and the creator spotlight for YouTube and Twitch [#4].
- Levels with rank cards and level roles, weekly recap and owner digest, member milestones,
  monthly invite contest, the self-assign role panel, the partner program, the starter
  quest, creator ownership verification, and the heartbeat plus downtime watchdog [#5].
- Automatic monthly tournaments, weekly challenges, Daily Word, and community touches
  (chat revival, join anniversaries, booster thanks and stipend, member of the month) [#7].
- Matchmaking queue (`/queue`), coin sinks (weekly raffle, Gift Hype, Spotlight), staff
  `/economy` and the economy audit in `docs/ECONOMY.md` [#9].
- `/help` built from the live command list, `/about`, a rotating status, and AutoMod gap
  filling in `public_mode.py` [#10].
- Game news from official Steam and RSS feeds, staff applications (`/apply staff`), and a
  text filter for member text the bot reposts [#12].
- Permission self-check (after start and daily, with a line in `/status`) and a retry loop
  for welcome cards that fail to post [#14].
- Seasonal events (Halloween, Winter Fest) with drops, a daily quest and `/event`; Steam
  account linking (`/link`); the `/vote` hub and the short `/join` link; AI `/catchup`
  summaries; and the hosting kit (`Dockerfile`, `docker-compose.yml`, `docs/HOSTING.md`,
  `server/migrate_host.py`) [#20].
- GitHub Pages mirror of the landing page (`.github/workflows/pages.yml`) and listing-site
  copy and banners (`docs/LISTING.md`, `assets/listing/`).

### Changed

- The repo was renamed to `discord-server` and the roadmap extended beyond the first four
  bot modules [#1].
- Front Desk Levels replaced the hosted Lurkr bot for XP and level roles [#5].
- The starter-quest reward now needs a Discord account at least 30 days old [#6]; the same
  account-age rule was then applied to other rewards and to counted company [#8, #11].
- The landing page was rebuilt on the lscaturchio.xyz design system [#10] and then matched
  to that site's header, layout and typography [#17].
- "18+" was removed from the tagline and marketing copy, and the "Why 18+?" FAQ was
  dropped [#18, #19].
- The server snapshot was refreshed after public mode, the phase 3 channels and later
  server changes [#1, #16].
- Container-related files keep LF line endings on every platform (`.gitattributes`) [#21].

### Fixed

- Squad-up races and failed closes found in testing; `/gamenight` cooldown claimed before
  awaiting and released on refusal [#1].
- Voice and squad coins are capped per day and deafened idlers no longer earn; the squad
  coin cap is checked and paid in one transaction [#1].
- Eighteen issues from the first code and security review [#1].
- Onboarding falls back cleanly when the server is at Discord's question cap [#6].
- Load, ping and member-facing text issues found in review [#11].
- Front Desk can post in read-only channels that were created before it existed [#13].
- Game-night and tournament events no longer fail with 403: the separate Create Events
  permission is requested and checked; free-games posting was repaired [#14].
- Front Desk can open ticket threads in the help channel [#15].

### Security

- `/lfg` pings are restricted to the intended roles and users, so member text cannot ping
  arbitrary roles [#1].
- Purchased colour roles are name-prefixed so they cannot impersonate staff roles [#1].
- AFK reasons are escaped so the bot cannot be made to render masked links [#1].
- Reward-farming and authorization gaps in the wave 3 features were closed (account-age
  checks on rewards and on the accounts that count toward them, staff-only actions) [#8].
- Further alt-farming hardening after review [#11].
- Slurs and other servers' invite links are refused in member text the bot reposts, since
  Discord AutoMod does not act on bots [#12].
- Invite links were kept out of the AutoMod allow lists recorded in the snapshot [#16].
