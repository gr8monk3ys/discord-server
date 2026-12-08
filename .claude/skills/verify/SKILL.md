---
name: verify
description: Boots the landing page (the Next.js app in site/) on a local dev server and checks the home page, the appeal page, the 404 and the CSP header. Does not start the Front Desk bot.
---

# Verify the landing page in a running dev server

The site is the only part of this repo that is safe to boot locally. It needs no environment variables for these pages.

1. Install: `cd site && bun install --frozen-lockfile`
2. From `site/`, start the dev server in the background (`.next/` is gitignored):

   ```bash
   mkdir -p .next && bun run dev -- -p 3131 > .next/dev.log 2>&1 &
   ```

3. Wait for it, then check:

   ```bash
   for i in $(seq 90); do curl -fsS -o /dev/null localhost:3131 && break; sleep 1; done
   curl -s -o /dev/null -w '%{http_code}\n' localhost:3131/         # 200
   curl -s localhost:3131/ | grep -o '<title>[^<]*</title>'         # <title>Chill Gamers · Discord server</title>
   curl -s -o /dev/null -w '%{http_code}\n' localhost:3131/appeal   # 200
   curl -s -o /dev/null -w '%{http_code}\n' localhost:3131/nope     # 404
   curl -s -D- -o /dev/null localhost:3131/ | grep -ic content-security-policy   # 1 (set per request by src/proxy.ts)
   ```

   A 500 means a page or `src/proxy.ts` is broken; read `.next/dev.log`.

4. Stop it: `pkill -f '[n]ext dev -p 3131'` (the brackets stop pkill matching its own shell). `next dev` writes an untracked `site/AGENTS.md`; delete it.

Do not start the bot (`bot/main.py`, `run_bot.bat`, the Docker image) to verify anything: it needs the live `DISCORD_TOKEN` and a second copy with that token breaks the one on the VPS. Bot and server-script changes are verified by their test suites (`./scripts/verify`, then `make check`); the server scripts dry-run unless given `--apply`, but still need the token.
