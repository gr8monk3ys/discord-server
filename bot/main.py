"""Front Desk: the server's always-on bot (while Lorenzo's PC is on).

    python main.py            # run the bot
    python main.py --invite   # print the invite link (see README)
"""

import argparse
import base64
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

import discord
from discord import app_commands
from discord.ext import commands

import config
from db import Database
from errors import reply_error, reply_for

# Logs go to stderr; emoji in channel names break the Windows codepage when
# output is redirected. Under pythonw (the startup task) there is no console at all.
for stream in (sys.stdout, sys.stderr):
    if stream is not None:
        stream.reconfigure(encoding="utf-8")
log = logging.getLogger("front_desk")

# Modules in build order. Each entry: (extension, privileged intents it needs).
MODULES = [
    ("cogs.lfg", set()),
    ("cogs.stats", {"members", "presences"}),  # game time; runs without them, gaming off
    ("cogs.growth", {"members", "message_content"}),  # invite tracking, Disboard bumps
    ("cogs.community", {"members"}),  # welcome flow, /report, mod log
    ("cogs.starboard", {"message_content"}),  # hall of fame
    ("cogs.clips", {"message_content"}),  # clip of the week
    ("cogs.tempvoice", set()),  # join-to-create voice
    ("cogs.events", set()),  # /gamenight, free games
    ("cogs.economy", {"message_content"}),  # coins: /daily, /balance, /give, /coinflip, /richest
    ("cogs.games", set()),  # /slots, /blackjack, /trivia, /predict
    ("cogs.shop", {"members"}),  # /shop, /buy, /season
    ("cogs.engagement", {"members", "message_content"}),  # QOTD, daily poll, counting, birthdays, auto game night Saturdays (AUTO_GAMENIGHT=off stops it)
    ("cogs.moderation", {"members", "message_content"}),  # /warn /timeout /cases /purge, anti-spam, anti-raid
    ("cogs.ops", set()),  # backups, health alerts, config drift, /status
    ("cogs.utility", {"presences"}),  # /remind, /afk, suggestions, stat channels, tickets
    ("cogs.cards", {"members"}),  # welcome cards after Onboarding
    ("cogs.tournaments", set()),  # /tournament create/start/cancel/bracket, brackets with prizes
    ("cogs.achievements", {"members"}),  # badges, /profile, /badges
    ("cogs.creators", set()),  # /creator link|verify|approve|unlink|list|remove, YouTube + Twitch alerts
    ("cogs.levels", {"members", "message_content"}),  # XP from chat + voice, level roles, /rank, /levels, /xp
    ("cogs.recap", {"members"}),  # weekly recap, owner digest, member milestones, monthly invite contest
    ("cogs.selfroles", set()),  # #roles self-assign panel + /roles
    ("cogs.partners", set()),  # /partner apply|remove, partner review cards, weekly dead-invite sweep
    ("cogs.quests", {"members"}),  # starter quest: /quest, 500-coin reward, day-1 nudge DM
    ("cogs.heartbeat", set()),  # heartbeat file for server/watchdog.py
    ("cogs.challenges", {"members"}),  # weekly challenges: Monday board, /challenges, Claim button, auto-claim
    ("cogs.wordgame", set()),  # Daily Word: /word guess|today|stats|leaderboard
    ("cogs.matchmaking", {"members"}),  # /queue join|leave|status, match voice channels + pings
    ("cogs.econstats", set()),  # /economy (staff): coin supply, minted vs burned, top sources and sinks
    ("cogs.helpdesk", set()),  # /help menu from the live command tree, /about, rotating presence
    ("cogs.news", set()),  # game news: official Steam/RSS feeds into each game's channel, /news test (staff)
    ("cogs.staffapps", set()),  # /apply staff|status, /apps list, staff application review cards
    ("cogs.seasonal", {"members"}),  # seasonal events: drops in general, daily quest, /event, end-of-event prizes
    ("cogs.gamelink", set()),  # /link steam|verify|approve|remove, /unlink, /accounts: Steam accounts on /profile
    ("cogs.votehub", set()),  # /vote hub, weekly bump thanks for Disboard bumpers
    ("cogs.catchup", {"message_content"}),  # /catchup AI summary of a public channel, /catchup-usage
    ("cogs.vibes", {"members"}),  # chat revival, join anniversaries, booster thanks + stipend, member of the month
    ("cogs.houses", {"members"}),  # three houses: /house, weekly House Cup, season trophy, /house-admin
    ("cogs.crew", {"members", "presences"}),  # Welcome Crew: /crew, crew ping for newcomers, greeting rewards, /crew-stats
    ("cogs.supporter", {"members"}),  # Supporter tier: /support, thank-you, stipend, /supporter grant|revoke
    ("cogs.forums", {"message_content"}),  # guides + setups forums: reaction, one-time post reward, recap line
    ("cogs.clipcast", {"members", "message_content"}),  # consented weekly clips to YouTube Shorts, /clipcast
    ("cogs.monkey", {"members", "message_content"}),  # Minecraft bridge: status panel, name links, chat relay, playtime
    ("cogs.wrapped", {"members"}),  # /wrapped year-in-review cards (Dec 1 - Jan 15), /wrapped-preview (staff)
    ("cogs.sitedata", {"members", "presences"}),  # landing page live data: aggregates file every 30 min, /sitedata refresh
    ("cogs.appeals", {"message_content"}),  # ban appeals from the website: review cards, /appeals list|code
    ("cogs.tonight", {"members", "presences"}),  # one line in general while people are in voice (TONIGHT=off)
    ("cogs.smpwatch", set()),  # one @SMP Ping when 3+ are on Monkey SMP (SMP_WATCH=off)
    ("cogs.fieldnotes", set()),  # the owner's weekly field notes, Sundays (FIELD_NOTES_* sources)
    ("cogs.welcomers", {"members"}),  # one @Welcomer ping when a newcomer first joins a public voice channel
    ("cogs.factions", set()),  # /faction register|charter: Monkey SMP faction sign-up posts, staff approve
    ("cogs.tebex", set()),  # Tebex webhook receiver: "pass ending" alerts in mod (off without TEBEX_WEBHOOK_SECRET)
    ("cogs.referral", set()),  # /referral codes; a Tebex purchase carrying one unlocks a wardrobe skin (off without REFERRALS=on)
    ("cogs.botm", {"members"}),  # /botm award: Base of the Month role and announcement (staff)
    ("cogs.smpcalendar", set()),  # Monkey SMP season calendar -> Discord events a week ahead (SMP_CALENDAR=off)
]

# Modules that stay in the repo but are not loaded: their commands, buttons and scheduled posts are
# off. The first thirteen are each something a member has to start, and none had been used once by
# 2026-11-09 (the server is small, and a bot that talks to nobody makes a quiet server look
# quieter). The last four were parked on 2026-11-17 for the scheduled posts they make to about ten
# active people. The tables and the data stay. Bring one back by deleting its line here, or set PARKED_MODULES in server/.env to
# the comma-separated list that should stay parked (short names; "none" loads everything).
PARKED = frozenset({
    "cogs.games",  # /slots, /blackjack, /trivia, /predict
    "cogs.tournaments",
    "cogs.creators",
    "cogs.partners",
    "cogs.challenges",  # the Monday challenge board
    "cogs.wordgame",
    "cogs.matchmaking",
    "cogs.staffapps",
    "cogs.gamelink",
    "cogs.catchup",
    "cogs.supporter",
    "cogs.forums",
    "cogs.clipcast",
    "cogs.houses",  # the three houses, Monday's House Cup result
    "cogs.clips",  # Sunday's clip-of-the-week poll and role
    "cogs.vibes",  # chat revival, member of the month; join anniversaries and booster thanks go with it
    "cogs.news",  # game news; with one #gaming channel every game's feed would land in it
    "cogs.smpcalendar",  # Monkey SMP's season events: only the Monkey SMP bot loads it (server/smp.env.example)
})


def _module_names(raw: str) -> set[str]:
    """Comma-separated short or full names ("ops, cogs.monkey") as extension names."""
    return {"cogs." + part.strip().removeprefix("cogs.") for part in raw.split(",") if part.strip()}


def parked(environ=None) -> frozenset[str]:
    """The extensions not to load. LOADED_MODULES, when set, names the only ones to load (a second
    bot, such as the Monkey SMP server's, runs from the same code with its own list); otherwise
    PARKED, or what PARKED_MODULES names instead."""
    environ = os.environ if environ is None else environ
    every = {ext for ext, _ in MODULES}
    if loaded := str(environ.get("LOADED_MODULES") or "").strip():
        return frozenset(every - _module_names(loaded))
    raw = str(environ.get("PARKED_MODULES") or "").strip()
    if not raw:
        return PARKED
    return frozenset(_module_names(raw) & every)


def loaded_modules(environ=None) -> list[tuple[str, set[str]]]:
    """MODULES without the parked ones, in build order."""
    skip = parked(environ)
    return [(ext, needs) for ext, needs in MODULES if ext not in skip]


PERMISSIONS = discord.Permissions(
    view_channel=True,
    send_messages=True,
    send_messages_in_threads=True,
    create_public_threads=True,
    create_private_threads=True,  # tickets
    manage_threads=True,
    embed_links=True,
    attach_files=True,
    read_message_history=True,
    add_reactions=True,
    manage_roles=True,
    send_polls=True,
    # Public server: invite tracking, temp voice, events, listings.
    manage_guild=True,
    manage_channels=True,
    create_instant_invite=True,
    move_members=True,
    connect=True,  # voice-channel events need View Channel + Connect there
    manage_events=True,
    create_events=True,  # split from Manage Events: creating an event needs this one
    # Moderation autopilot: timeouts and spam cleanup.
    moderate_members=True,
    manage_messages=True,
    pin_messages=True,  # split from Manage Messages: the Spotlight and the Monkey SMP panel are pinned
    # Stage events (watch parties, Town Hall): Discord asks for Manage Channels, Move Members
    # and Mute Members in the stage channel. The first two are above.
    mute_members=True,
    ban_members=True,  # /ban, and unbanning when a ban appeal is accepted
)

def build_intents(privileged: bool = True) -> discord.Intents:
    """Only ask for the privileged intents that loaded modules need, so the bot
    still connects before they're switched on in the Developer Portal."""
    intents = discord.Intents.default()
    if privileged:
        for _, needs in loaded_modules():
            for name in needs:
                setattr(intents, name, True)
    return intents


class FrontDesk(commands.Bot):
    def __init__(self, settings: config.Settings, privileged: bool = True, sync: bool = True):
        super().__init__(
            command_prefix=commands.when_mentioned,
            intents=build_intents(privileged),
            allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=True),
        )
        self.settings = settings
        self.sync_commands = sync
        self.guild_ref = discord.Object(id=settings.guild_id)
        self.db = Database(config.DATA_DIR / "front_desk.db")

    async def setup_hook(self) -> None:
        await self.db.connect()
        version = await self.db.migrate()
        log.info("database ready (schema v%s)", version)
        self.tree.on_error = self.on_app_command_error
        skipped = sorted(ext.removeprefix("cogs.") for ext in parked())
        if skipped:
            log.info("parked modules, not loaded: %s", ", ".join(skipped))
        for extension, _ in loaded_modules():
            await self.load_extension(extension)
        if self.sync_commands:  # the fallback restart reuses the commands just synced
            self.tree.copy_global_to(guild=self.guild_ref)
            synced = await self.tree.sync(guild=self.guild_ref)
            log.info("synced %d commands: %s", len(synced), ", ".join(c.name for c in synced))

    async def on_ready(self) -> None:
        if self.get_guild(self.settings.guild_id) is None:
            log.error("Front Desk isn't in the server (GUILD_ID %s). Invite it: python main.py --invite",
                      self.settings.guild_id)
        else:
            log.info("logged in as %s", self.user)

    async def close(self) -> None:
        await super().close()  # unloads cogs and stops loops first
        await self.db.close()

    async def on_app_command_error(self, interaction: discord.Interaction,
                                   error: app_commands.AppCommandError) -> None:
        log.error("/%s failed", interaction.command.name if interaction.command else "?", exc_info=error)
        await reply_error(interaction, reply_for(error))


def app_id_from_token(token: str) -> int:
    """The token's first segment is the bot's user id, base64-encoded."""
    first = token.split(".")[0]
    return int(base64.b64decode(first + "=" * (-len(first) % 4)))


def setup_logging() -> None:
    config.DATA_DIR.mkdir(exist_ok=True)
    file_handler = RotatingFileHandler(config.DATA_DIR / "bot.log", maxBytes=1_000_000,
                                       backupCount=3, encoding="utf-8")
    if sys.stderr is not None:
        discord.utils.setup_logging(level=logging.INFO)  # console
    discord.utils.setup_logging(handler=file_handler, level=logging.INFO, root=True)


def single_instance_lock():
    """Hold an exclusive lock on data/bot.lock for the life of the process, so a
    second copy (startup task + run_bot.bat) can't answer every click twice."""
    config.DATA_DIR.mkdir(exist_ok=True)
    handle = open(config.DATA_DIR / "bot.lock", "a+")
    try:
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise SystemExit("Front Desk is already running (another process holds data/bot.lock).")
    return handle


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--invite", action="store_true", help="print the invite link and exit")
    args = parser.parse_args()
    settings = config.load_settings()

    if args.invite:
        print(discord.utils.oauth_url(
            app_id_from_token(settings.token),
            permissions=PERMISSIONS,
            guild=discord.Object(id=settings.guild_id),
            scopes=("bot", "applications.commands"),
            disable_guild_select=True,
        ))
        return

    lock = single_instance_lock()  # noqa: F841 (held until exit)
    setup_logging()
    try:
        FrontDesk(settings).run(settings.token, log_handler=None)
    except discord.PrivilegedIntentsRequired:
        log.warning("Server Members / Presence intents aren't enabled in the Developer Portal; "
                    "running without them (game time is off until they are).")
        FrontDesk(settings, privileged=False, sync=False).run(settings.token, log_handler=None)


if __name__ == "__main__":
    main()
