"""Monkey SMP's season calendar in Discord's Events list (rules in logic/smpcalendar.py).

Every 30 minutes the cog reads the published Season calendar (an .ics file, SMP_CALENDAR_URL or
the Season 1 file in the public monkey-smp-server repo). Each event that starts within a week and
has no Discord event yet becomes one: an external scheduled event at the server address, so members
can tap Interested and Discord reminds them when it starts. One line in 📣・announcements says it
is up, with no pings. Each calendar UID's record goes in `meta` (`smpcalendar:<uid>`: the Discord
event's id and the time and name it was given), so an event is made once, and one a moderator
deletes stays deleted. When the calendar later moves or renames an event that hasn't started, the
Discord event is edited to match; when the calendar marks it CANCELLED, it is cancelled in Discord.

It runs the Discord side only. The game events themselves (King of the Hill, a Supply Drop) still
need someone in game at the time (monkey-smp-server, docs/relaunch/staff-guide.md).

- Only the Monkey SMP bot loads it (server/smp.env.example); Front Desk keeps it parked.
- A calendar that can't be read, or a 403 on Create Events, is logged once and tried again next
  time; nothing is recorded until the event exists.
- No member data: it reads a public file and writes its own events.
- SMP_CALENDAR=off runs nothing.
"""

import logging
import os
import time
from datetime import datetime, timezone

import aiohttp
import discord
from discord.ext import commands, tasks

import config
from logic import smpcalendar as L

log = logging.getLogger(__name__)

FETCH_TIMEOUT = 15
USER_AGENT = "FrontDesk/1.0 (Monkey SMP calendar)"
NO_PINGS = discord.AllowedMentions.none()


def now() -> int:
    return int(time.time())


async def read_capped(stream, limit: int = L.MAX_BYTES) -> bytes:
    """The whole body, chunk by chunk to the end (one read(n) returns only what has arrived so far, so
    a body split over several chunks would lose its later events). Refuses one over `limit` bytes."""
    body = bytearray()
    async for chunk in stream.iter_chunked(64 * 1024):
        body += chunk
        if len(body) > limit:
            raise L.CalendarError("calendar too big")
    return bytes(body)


async def fetch_calendar(url: str) -> str:
    """The calendar's text, at most L.MAX_BYTES. Raises L.CalendarError on any failure."""
    timeout = aiohttp.ClientTimeout(total=FETCH_TIMEOUT)
    try:
        async with aiohttp.ClientSession(timeout=timeout, headers={"User-Agent": USER_AGENT}) as session:
            async with session.get(url) as resp:
                if resp.status != 200:
                    raise L.CalendarError(f"HTTP {resp.status}")
                body = await read_capped(resp.content)
    except (aiohttp.ClientError, TimeoutError) as exc:
        raise L.CalendarError(type(exc).__name__) from exc
    return body.decode("utf-8", errors="replace")


class SmpCalendar(commands.Cog):
    def __init__(self, bot, environ=None, fetch=None):
        self.bot = bot
        self.settings = L.read_settings(os.environ if environ is None else environ)
        self.fetch = fetch or fetch_calendar
        self.said: set[str] = set()

    async def cog_load(self) -> None:
        for problem in self.settings.problems:
            log.warning("smpcalendar: %s", problem)
        if self.settings.enabled:
            log.info("smpcalendar: on (%s)", self.settings.url)
            self.tick.start()
        else:
            log.info("smpcalendar: off (SMP_CALENDAR=off)")

    async def cog_unload(self) -> None:
        self.tick.cancel()

    @property
    def db(self):
        return self.bot.db

    def once(self, key: str, text: str, *args) -> None:
        if key not in self.said:
            self.said.add(key)
            log.warning(text, *args)

    async def made(self, uid: str) -> L.Made | None:
        return L.load_record(await self.db.meta_get(L.KEY_PREFIX + uid))

    async def run_once(self) -> int:
        """Make the due events. Returns how many were made."""
        guild = self.bot.get_guild(self.bot.settings.guild_id)
        if guild is None:
            return 0
        try:
            events = L.parse(await self.fetch(self.settings.url))
        except L.CalendarError as exc:
            self.once("fetch", "smpcalendar: couldn't read the calendar (%s); trying again later", exc)
            return 0
        self.said.discard("fetch")
        t = now()
        made: set[str] = set()
        for ev in events:
            rec = await self.made(ev.uid)
            if rec is None:
                continue
            made.add(ev.uid)
            action = L.change(rec, ev, t)
            if action is not None:
                await self.follow(guild, rec, ev, action)
        count = 0
        for ev in L.due(events, made, t):
            if not await self.make(guild, ev):
                break  # Discord said no: the next check tries again
            count += 1
        return count

    async def make(self, guild, ev: L.CalEvent) -> bool:
        try:
            event = await guild.create_scheduled_event(
                name=L.event_name(ev),
                description=L.event_description(ev),
                start_time=datetime.fromtimestamp(ev.start, timezone.utc),
                end_time=datetime.fromtimestamp(ev.end, timezone.utc),
                entity_type=discord.EntityType.external,
                location=L.event_location(ev),
                privacy_level=discord.PrivacyLevel.guild_only,
                reason="Monkey SMP season calendar",
            )
        except discord.Forbidden:
            self.once("forbidden", "smpcalendar: missing the Create Events permission (Server Settings -> Roles "
                      "-> the bot's role); trying again later")
            return False
        except discord.HTTPException as exc:
            self.once("http", "smpcalendar: Discord wouldn't create %s (%s)", ev.uid, type(exc).__name__)
            return False
        self.said.discard("forbidden")
        self.said.discard("http")
        await self.db.meta_set(L.KEY_PREFIX + ev.uid, L.record(event.id, ev))
        log.info("smpcalendar: made %s (%s)", ev.uid, event.id)
        await self.announce(guild, event, ev)
        return True

    async def follow(self, guild, rec: L.Made, ev: L.CalEvent, action: str) -> None:
        """Bring a made Discord event in line with the calendar: edit it, or cancel it. A Discord
        event a moderator deleted is left gone; a failure is tried again next check."""
        event = guild.get_scheduled_event(rec.event_id)
        if event is None:
            self.once(f"gone:{ev.uid}", "smpcalendar: the Discord event for %s is gone; not %sing it",
                      ev.uid, action.removesuffix("e"))
            return
        try:
            if action == "cancel":
                await event.cancel(reason="Cancelled in the Monkey SMP season calendar")
            else:
                await event.edit(name=L.event_name(ev), description=L.event_description(ev),
                                 start_time=datetime.fromtimestamp(ev.start, timezone.utc),
                                 end_time=datetime.fromtimestamp(ev.end, timezone.utc),
                                 reason="Moved in the Monkey SMP season calendar")
        except discord.HTTPException as exc:
            self.once(f"{action}:{ev.uid}", "smpcalendar: couldn't %s %s (%s)", action, ev.uid,
                      type(exc).__name__)
            return
        await self.db.meta_set(L.KEY_PREFIX + ev.uid, L.record(rec.event_id, ev, cancelled=action == "cancel"))
        log.info("smpcalendar: %s %s (%s)", "cancelled" if action == "cancel" else "moved", ev.uid, rec.event_id)

    async def announce(self, guild, event, ev: L.CalEvent) -> None:
        channel = config.match_by_name(guild.text_channels, config.ANNOUNCEMENTS_CHANNEL)
        if channel is None:
            self.once("channel", "smpcalendar: no %s channel; the event is up without a post",
                      config.ANNOUNCEMENTS_CHANNEL)
            return
        when = datetime.fromtimestamp(ev.start, timezone.utc)
        text = L.announce_text(discord.utils.escape_markdown(L.event_name(ev)),
                               discord.utils.format_dt(when, "F"), discord.utils.format_dt(when, "R"),
                               event.url)
        try:
            await channel.send(text, allowed_mentions=NO_PINGS)
        except discord.HTTPException:
            self.once("send", "smpcalendar: couldn't post in %s", config.ANNOUNCEMENTS_CHANNEL)

    @tasks.loop(seconds=L.CHECK_EVERY)
    async def tick(self) -> None:
        try:
            await self.run_once()
        except Exception:
            log.exception("smpcalendar: check failed")

    @tick.before_loop
    async def before_tick(self) -> None:
        await self.bot.wait_until_ready()


async def setup(bot) -> None:
    await bot.add_cog(SmpCalendar(bot))
