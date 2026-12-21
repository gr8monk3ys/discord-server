# CLAUDE.md

A Discord server managed as code: a client theme (`theme/`), one-shot setup scripts that create
roles, channels, Onboarding and AutoMod from `server/layout.py` (`server/`), and Front Desk, the
server's own discord.py bot (`bot/`). `README.md` is the feature list and runbook; the design and
build history is `docs/superpowers/specs/2026-10-01-front-desk-bot-design.md`.

**This repo is public.** Never commit `.env`, tokens, IDs of the live server, member names or
anything from `bot/data/` (the SQLite DB, logs and lock file live there and are gitignored).

## How we work

`.claude/settings.json` loads four plugins from the `lorenzos-claude-code`
marketplace (gr8monk3ys/skills), in every clone and every cloud session. Use
them every time, not only when one happens to trigger:

- **Matt Pocock's skills** (`mattpocock-skills`) for the engineering process:
  `grilling` before building something new, `tdd` for any behaviour change,
  `diagnosing-bugs` for bugs, `code-review` before calling work done and `pr`
  for the PR body. Prefer them over overlapping skills from other plugins.
- **Impeccable** for any UI, layout, styling or on-screen copy: run
  `/impeccable critique` or `/impeccable audit` on it before you're done.
- **Ponytail** is always on: the simplest code that works, no unrequested
  abstractions or dependencies. Run `ponytail-review` on the diff before
  opening a PR and cut what the task didn't need.
- **Tests:** `./scripts/verify` is the fast gate (CI's Ruff and both pytest
  suites, then the site's lint, knip, typecheck, depcruise and Vitest with
  coverage; no Docker image, `next build`, Playwright or Lighthouse). A hook
  runs it before a session can finish and won't let it end while it fails.
  Still run `make check` before a PR, and let CI cover the image and the
  browser checks. Never skip, weaken or delete a test to get it green.

## Where things live

- `server/layout.py` source of truth for games, roles, channels and their emoji names; the bot
  imports it (via `bot/config.py`), so the setup scripts and the bot always agree
- `server/setup_server.py` (first build), `polish_server.py` (Community, AutoMod, media lock; Onboarding only
  while it is off with no questions, so a re-run never replaces the live questions and default channels),
  `public_mode.py` (later changes; adds what is missing and never deletes, but for games in
  `layout.RETIRED_GAMES` it drops their options from the "What do you play?" question, in
  `game_options` when that step adds a new game and otherwise in `retire_games`, and
  `retire_games` moves their channels into the staff-only `99 · archive` category, and
  `retire_channels` does the same for `layout.RETIRED_CHANNELS` and for the old channel of a listed
  game that is not in `layout.GAME_CHANNELS`, after taking them off Onboarding; it renames
  categories by their "was" names, makes a missing public category after the one before it, and
  `moved_channels` moves a layout channel sitting in another layout category into its own),
  `focus_mode.py` (Onboarding only: cuts the default channels to the core in
  `ONBOARDING_DEFAULT_CHANNELS` and adds one opt-in question; `--plan`, `--revert`),
  `expressions.py` (emoji and soundboard upload),
  `snapshot_server.py` + `snapshot_lib.py` (read-only config dump to `server/snapshot/*.json`),
  `publish_site_data.py` + `site_schema.py` (push the landing page's live data),
  `register_linked_roles.py` (Linked Roles metadata, `docs/LINKED_ROLES.md`)
- `site/` the landing page: a Next.js 16 app (App Router, TypeScript, Tailwind v4, bun) on the
  lscaturchio.xyz stack since the owner asked for it on 2026-10-29 (`site/README.md`). Its route
  handlers (`site/src/app/api/`, code in `site/src/server/`: ban appeal form, Linked Roles) read
  their secrets from Vercel environment variables, never from `server/.env`
- `bot/main.py` entry point; `MODULES` lists every cog with the privileged intents it needs
- `bot/logic/<name>.py` pure rules (no Discord I/O), `bot/cogs/<name>.py` Discord I/O
- `bot/db.py` SQLite via aiosqlite with append-only `MIGRATIONS`; `bot/economy.py` the only code
  that moves coins (ledger row + wallet update in one transaction)
- `bot/config.py` channel/role names and settings; `bot/style.py` embed colours;
  `bot/cogkit.py` helpers the cogs share (`is_staff`: import it, don't write another)
- `assets/` generated server icon, emoji and sounds plus the scripts that generate them
- `theme/field-notebook.theme.css` Vencord/BetterDiscord theme

## Commands

The bot and scripts share one virtualenv at `server/.venv` (gitignored); it runs on Python 3.11.

- Install: `python -m venv server/.venv`, then `server/.venv/Scripts/pip install -r requirements-dev.txt`
  (the runtime pins in `bot/requirements.txt` plus pytest and ruff; `server/requirements.txt` is a
  subset of the runtime pins). A new third-party import needs a line in `bot/requirements.txt`.
- Bot tests: `cd bot && ../server/.venv/Scripts/python -m pytest -q -p no:warnings` (~4,200 tests, a few minutes)
- Server tests: `cd server && .venv/Scripts/python -m pytest -q tests` (about 275 tests)
- Site: `cd site && bun install --frozen-lockfile`, then `bun run lint`, `bun run typecheck`,
  `bun run test` (Vitest: route handlers, page markup, the live-data check; no network),
  `bun run build` and `bun run test:e2e` (Playwright against the production build). CI pins bun 1.3.9;
  keep `site/bun.lock` in the version-1 format it reads (`bunx bun@1.3.9 install`)
- Lint: `server/.venv/Scripts/ruff check .` from the repo root (`ruff.toml`: bug-catching rules only,
  no formatter). `pyrightconfig.json` is for editors; pyright is not clean and is not part of CI.
- Everything CI runs except the Docker image, Lighthouse and Playwright: `make check` (needs `bun install --frozen-lockfile` in `site/`).
  The pre-commit hook (`.pre-commit-config.yaml`, `pre-commit install`) runs ruff and the site's lint, types and `depcruise`.
- Domain terms are in `GLOSSARY.md`; decisions in `docs/adr/`.
- Every server script dry-runs by default and changes Discord only with `--apply`.
- `python main.py --invite` (in `bot/`) prints the invite link with the permissions the bot needs.

CI (`.github/workflows/ci.yml`) runs ruff, both Python test suites, a build of the bot's Docker image with a smoke check
inside it, and the site job (the bun steps above) on every pull request and push to
`main`; still run them locally before pushing.

## Conventions

- New tables go in a **new** `MIGRATIONS` entry; never edit a shipped migration.
- Coins move only through `bot/economy.py` (`*_tx` variants inside `db.transaction()`); payouts
  carry a `ref` so they can't be paid twice.
- Member-authored text is sent with `ping_only(...)` or `AllowedMentions.none()`, and markdown in
  bot-authored text is escaped (masked links, impersonation).
- Purchased colour roles are prefixed so they can't look like staff roles.
- Scheduled jobs use Pacific time (`TZ` overrides), catch up once after downtime and never run twice.
- Scheduled jobs go through `bot/jobs.py` (`due` / `done` / `run_due`), not hand-written `first_seen:` and
  `jobs` rows; the period key strings are live data, so never change their format (`docs/ARCHITECTURE.md`).
- A recurring prompt that asks members for a response (a question, a poll) goes through
  `bot/quietgate.py`: `allowed` before picking anything, `posted` after the send.
- Snapshots use names, not IDs, and sorted output so `git diff server/snapshot` is meaningful.
- A new module = `logic/` + tests, `cogs/`, then an entry in `MODULES` (README "Adding a module").

## Gotchas

- Role order: Front Desk sits below Keeper/Moderator and cannot move roles to or above its own
  position. Never reorder roles near the bot (`setup_server.py` calls `edit_role_positions`); use
  `public_mode.py`, which never reorders roles or deletes anything (it adds; it also renames
  categories by their "was" names, makes a category marked `public_mode_creates`, moves a layout
  channel sitting in another layout category into its own, drops the Onboarding options of retired
  games and archives their channels; read its dry run first). Roles the bot hands out must sit below it.
- The live bot runs in Docker on one Linux host (`/srv/front-desk/repo`, `docs/HOSTING.md`, "The live host"),
  not on a PC. Never start a second copy anywhere with the same token: `bot/data/bot.lock` only
  protects one machine. On Windows, `run_bot.bat` and `server/install_watchdog.ps1` are for a
  rollback only.
- On that host the checkout is root's and only `bot/data` is `frontdesk`'s, which the container writes
  to too: don't work on files in there as root (it follows symlinks), go through the container. Leave
  the server's Minecraft files and containers alone. Before a long stop there, run
  `python3 server/watchdog.py --alert-only --pause 60` as `frontdesk`, or it alerts #mod-log.
- The `site-data` branch is not a code branch: it holds one force-pushed, parentless commit
  with `stats.json` and a `site/vercel.json` that stops Vercel building it, written only by
  `server/publish_site_data.py`. Never
  commit to it, merge it, rebase onto it or delete it; the landing page reads it.
- Soundboard uploads must be MP3 (discord.py only accepts MP3); `make_sounds.py` needs ffmpeg.

## Agent skills

### Issue tracker

GitHub Issues on `gr8monk3ys/discord-server`, via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical roles, label string equal to role name. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.
