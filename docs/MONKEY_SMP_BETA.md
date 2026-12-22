# Monkey SMP Season 1 closed beta

Everything for the closed beta of Monkey SMP's Season 1 relaunch: the announcement to post, the sign-up
questions, and the steps around them. Season 1 opens **Saturday 30 January 2027, 5 PM Pacific**; the beta runs
**Monday 25 to Thursday 28 January**, once Season I has ended (23 January), with a whitelist of the testers.
The Minecraft server is moving from the rented VPS to Lorenzo's own Linux machine (discord-server PR 98), so
the join address and the Bedrock port are **to be confirmed**; nothing here names them. The world is wiped for launch on Friday 29 January. The relaunch itself is planned in
gr8monk3ys/monkey-smp-server (`docs/relaunch/`; the beta dates are from its PR 242).

## Which Discord

Monkey SMP is moving to its own Discord server (`docs/HOSTING.md`, "The Monkey SMP bot"). `layout.py` and
`public_mode.py` manage only this server, Lorenzo's Server, so where the beta lives depends on where Monkey SMP
is when sign-ups open:

- **Still in this server:** `public_mode.py` makes everything (steps below, path A).
- **Already in its own Discord:** make the role and channel there by hand (path B). `public_mode.py` has no
  per-section switch, so any later `--apply` here would still create the role, channel and pinned post; if the
  beta moves, remove the `Beta Tester` role and the `🧪・smp-beta` entry from `layout.py` first.

What `layout.py` adds for path A:

- **@Beta Tester**: a plain role (no colour, no permissions). Staff give it to the picked testers.
- **🧪・smp-beta**: a private channel at the end of `04 · monkey smp`. Only @Beta Tester, Keeper and Moderator
  see it. Front Desk pins the welcome post (`layout.POSTS["smp-beta"]`): dates, the wipe, what to test and where
  to report.

## Steps

1. **Make the role and channel.**
   - Path A, this server: `cd server`, then `.venv\Scripts\python public_mode.py` (dry run: "create
     @Beta Tester" under Roles, "create #🧪・smp-beta (private)" under Private spaces, the post under Posts) and
     `--apply`.
   - Path B, the Monkey SMP Discord: in Server Settings, Roles, create **Beta Tester** with no colour and no
     permissions. Create a text channel **🧪・smp-beta**, make it private, and add Beta Tester and the staff
     roles. Post and pin the welcome text from `layout.POSTS["smp-beta"]`, with that server's bug forum and
     ticket channel in place of `{#smp-forum}` and `{#help}`.
2. **Make the sign-up form** from the questions below and put its link in the announcement. On path B, swap the
   announcement's and form's channel names for that server's.
3. **Post the announcement** in the announcements channel. Suggested image: the relaunch's Discord banner
   (`marketing/discord-server-banner-960x540.png` in the relaunch kit).
4. **Friday 22 January, sign-ups close.** Pick testers: about half Java and half Bedrock, with some on phones and
   consoles, and Season I players first. Give each @Beta Tester and DM them that they're in.
5. **Whitelist them** on the Minecraft server: `/whitelist add <name>` for Java, `/fwhitelist add <gamertag>`
   for Bedrock (Floodgate's command, no `.` prefix needed). `fwhitelist` only works for a player who has joined
   a Geyser server before; for one who hasn't, turn the whitelist off, let them join once, add them with
   `/whitelist add ".<gamertag>"` and turn it back on.
6. **Monday 25 January, the beta opens.** Post the confirmed Java address and the Bedrock address and port in
   🧪・smp-beta. They aren't in the pinned post because the move to the home machine may change them.
7. **Thursday 28 January, the beta ends.** Path A: in `layout.py`, move the `🧪・smp-beta` entry out of
   `04 · monkey smp` in `CATEGORIES` and into `RETIRED_CHANNELS` (the step skips a channel the layout still
   lists), update the tests that name it (`BETA` in `server/tests/test_smp_season.py`, which looks it up in
   `CATEGORIES`, and `PRIVATE` in `test_focus_mode.py`), then run `public_mode.py --apply`: it moves the channel into the staff-only archive. Path B: make the channel
   read-only or archive it by hand. Take @Beta Tester back if you like; the role itself can stay.

If beta footage will go into public clips (the relaunch calendar plans beta clips on 26 and 27 January), say so in
🧪・smp-beta when testers join.

## The announcement

For 📣・announcements. It fits one message (about 1,600 characters). Replace `[SIGN-UP LINK]`.

```
**@everyone Closed beta: help us break Season 1 before it opens. 🐒**

Season 1 launches Saturday 30 January, 5 PM Pacific / 8 PM Eastern. Before that, we need testers.

**What's new**
🪙 The economy SMP has a server shop, an auction house and player trading. Everyone starts broke.
❤️ With lifesteal, a kill outside safe zones steals a heart. You start with 10 and can hold 20.
🏠 A golden shovel claims your base and protects it from griefing and theft, though not from fights.
📱 Java and Bedrock with no mods, so phone, console and PC all play in the same jungle.
🆓 Free to play. The store is cosmetic only and nothing you can buy gives an edge.

**Beta dates**
Monday 25 January to Thursday 28 January, right after Season I ends on 23 January.
The beta world is wiped when the beta ends. Nothing you earn carries into Season 1.

**What testers do**
🛒 Buy, sell, list and bid in the shop and auction house, and tell us what's too cheap or too pricey.
❤️ Fight, lose hearts, withdraw only hearts above the starting 10 and try a revive.
🏠 Claim a base, trust a friend, then try to grief it. You shouldn't be able to.
📱 Join from a phone, tablet or console and check every menu works with taps.
🐛 Post bugs in #🚩・smp-forum with the Bug tag. Dupes go in a private ticket in #🆘・help, never in public.

**How to sign up**
Fill in the form by Friday 22 January: [SIGN-UP LINK]
It takes about two minutes. We'll pick a mix of Java and Bedrock players, and if you're in, you'll get the @Beta Tester role before 25 January, and the address when the beta opens.
```

No tester reward is promised. A "Beta Tester tag in Season 1" line would be a promise; add one only if it's
decided.

## Sign-up questions

The form asks for no age, email, real name or location: many players are under 18, and the beta doesn't need
them. In Google Forms, set "Collect email addresses" to Do not collect.

**Title:** Monkey SMP Season 1: closed beta sign-up

**Description:** The closed beta runs Monday 25 January to Thursday 28 January, right after Season I ends.
The beta world is wiped when it ends, so nothing carries into Season 1. Sign-ups close Friday 22 January. If
you're picked, you'll get a DM on Discord before 25 January.

1. **What's your Discord username?** Short answer, required. Your username, not your display name, so we can DM
   you.
2. **What's your Minecraft name?** Short answer, required. Your Java username or Bedrock gamertag, exactly as it
   appears in game.
3. **How will you play?** Checkboxes, required: Java (PC or Mac) · Bedrock on a phone or tablet · Bedrock on
   Windows · Bedrock on a console (Xbox, PlayStation, Switch).
4. **When do you usually play?** Checkboxes, required, times in Pacific: Weekday afternoons (noon to 5 PM) ·
   Weekday evenings (5 to 10 PM) · Weekday late nights (after 10 PM) · Weekend days · Weekend evenings.
5. **About how many hours could you play during the beta?** Multiple choice, required: Under 3 · 3 to 8 · 8 to
   15 · More than 15.
6. **What do you want to test?** Checkboxes, required: The shop and selling · The auction house and trading ·
   Hearts and PvP · Claims · Joining and menus on Bedrock · Trying to break things (dupes, exploits, lag) ·
   Other.
7. **Have you played Monkey SMP before?** Multiple choice, required: Yes, in Season I · Yes, before Season I ·
   No, I'm new.
8. **Have you played an economy or lifesteal server before?** Multiple choice, optional: Economy · Lifesteal ·
   Both · Neither.
9. **Do you make Minecraft videos or stream?** Short answer, optional. Paste your channel link. Not needed to
   get in.
10. **Anything else we should know?** Paragraph, optional.
11. **Beta agreement.** Checkbox, required: I understand the beta world is wiped when the beta ends, and I'll report
    bugs in #smp-forum and any dupe privately in a ticket.

**Confirmation message:** Thanks! If you're picked, you'll get a Discord DM and the @Beta Tester role before
25 January. Keep your DMs open to members of this server.
