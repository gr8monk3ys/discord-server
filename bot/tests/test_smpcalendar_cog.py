"""Offline tests for cogs.smpcalendar: a real in-memory SQLite database, a fake guild and a fake
calendar fetch. No network."""

import asyncio
from types import SimpleNamespace

import discord

import config
import db as dbmod
from cogs import smpcalendar as cogmod
from cogs.smpcalendar import SmpCalendar
from logic import smpcalendar as L
from tests.test_smpcalendar import ICS

GUILD_ID = 999
LAUNCH = L.parse(ICS)[0]


def run(coro):
    return asyncio.run(coro)


class FakeText:
    def __init__(self, name):
        self.name = name
        self.sent = []

    async def send(self, content=None, **kwargs):
        self.sent.append(dict(content=content, **kwargs))


class FakeGuild:
    def __init__(self):
        self.id = GUILD_ID
        self.announcements = FakeText(config.ANNOUNCEMENTS_CHANNEL)
        self.text_channels = [FakeText("💬・general"), self.announcements]
        self.created = []
        self.events = {}
        self.fail = None

    async def create_scheduled_event(self, **kwargs):
        if self.fail is not None:
            raise self.fail
        self.created.append(kwargs)
        n = 800 + len(self.created)
        self.events[n] = FakeEvent(n)
        return self.events[n]

    def get_scheduled_event(self, event_id):
        return self.events.get(event_id)


class FakeEvent:
    def __init__(self, n):
        self.id = n
        self.url = f"https://discord.com/events/{GUILD_ID}/{n}"
        self.edits = []
        self.cancelled = False

    async def edit(self, **kwargs):
        self.edits.append(kwargs)

    async def cancel(self, **kwargs):
        self.cancelled = True


class FakeBot:
    def __init__(self, db, guild):
        self.db = db
        self.guild = guild
        self.settings = SimpleNamespace(guild_id=GUILD_ID)

    def get_guild(self, guild_id):
        return self.guild if guild_id == GUILD_ID else None


def forbidden():
    return discord.Forbidden(SimpleNamespace(status=403, reason="Forbidden"), "Missing Permissions")


def with_env(fn, monkeypatch, text=ICS):
    async def go():
        db = dbmod.Database(":memory:")
        await db.connect()
        await db.migrate()
        guild = FakeGuild()
        env = SimpleNamespace(db=db, guild=guild, t=LAUNCH.start - L.AHEAD, text=text, fetched=[])

        async def fetch(url):
            env.fetched.append(url)
            if isinstance(env.text, Exception):
                raise env.text
            return env.text
        env.cog = SmpCalendar(FakeBot(db, guild), environ={}, fetch=fetch)
        monkeypatch.setattr(cogmod, "now", lambda: env.t)
        try:
            await fn(env)
        finally:
            await db.close()
    run(go())


def test_makes_the_weeks_event_once_and_announces_it_without_pings(monkeypatch):
    async def go(env):
        assert await env.cog.run_once() == 1
        assert env.fetched == [L.DEFAULT_URL]
        (ev,) = env.guild.created
        assert ev["name"] == "Monkey SMP: Season 1 opens"
        assert ev["entity_type"] is discord.EntityType.external
        assert ev["location"] == "Monkey SMP"  # the launch event has no LOCATION line
        assert int(ev["start_time"].timestamp()) == LAUNCH.start and int(ev["end_time"].timestamp()) == LAUNCH.end
        (post,) = env.guild.announcements.sent
        assert "Season 1 opens" in post["content"] and "https://discord.com/events/999/801" in post["content"]
        assert post["allowed_mentions"].to_dict()["parse"] == []
        assert L.load_record(await env.db.meta_get(L.KEY_PREFIX + LAUNCH.uid)).event_id == 801
        env.t += 3600
        assert await env.cog.run_once() == 0  # made once, even after a restart reads meta again
        assert len(env.guild.created) == 1
    with_env(go, monkeypatch)


def test_nothing_before_the_week_and_nothing_once_started(monkeypatch):
    async def go(env):
        env.t = LAUNCH.start - L.AHEAD - 60
        assert await env.cog.run_once() == 0
        env.t = LAUNCH.start + 60  # the launch has begun; King of the Hill is over a week away
        assert await env.cog.run_once() == 0
        assert env.guild.created == []
    with_env(go, monkeypatch)


def test_a_403_records_nothing_and_the_next_check_tries_again(monkeypatch):
    async def go(env):
        env.guild.fail = forbidden()
        assert await env.cog.run_once() == 0
        assert await env.db.meta_get(L.KEY_PREFIX + LAUNCH.uid) is None
        env.guild.fail = None  # the owner gave the bot Create Events
        assert await env.cog.run_once() == 1
    with_env(go, monkeypatch)


def test_an_unreadable_calendar_makes_nothing(monkeypatch):
    async def go(env):
        env.text = "<html>404</html>"
        assert await env.cog.run_once() == 0
        env.text = L.CalendarError("HTTP 500")
        assert await env.cog.run_once() == 0
        assert env.guild.created == []
    with_env(go, monkeypatch)


def test_no_announcements_channel_still_makes_the_event(monkeypatch):
    async def go(env):
        env.guild.text_channels = [FakeText("💬・general")]
        assert await env.cog.run_once() == 1
        assert len(env.guild.created) == 1
    with_env(go, monkeypatch)


def test_off_runs_nothing():
    cog = SmpCalendar(SimpleNamespace(), environ={"SMP_CALENDAR": "off"}, fetch=None)
    assert cog.settings.enabled is False


class ChunkedStream:
    """aiohttp's StreamReader as it delivers a body split over several network chunks."""

    def __init__(self, chunks):
        self.chunks = chunks

    async def iter_chunked(self, n):
        for chunk in self.chunks:
            yield chunk


def test_a_calendar_split_over_chunks_is_read_whole():
    raw = ICS.encode()
    chunks = [raw[i:i + 100] for i in range(0, len(raw), 100)]
    body = run(cogmod.read_capped(ChunkedStream(chunks)))
    assert body == raw and len(L.parse(body.decode())) == 3


def test_a_calendar_over_the_limit_is_refused():
    try:
        run(cogmod.read_capped(ChunkedStream([b"x" * 60, b"x" * 60]), limit=100))
    except L.CalendarError as exc:
        assert "too big" in str(exc)
    else:
        raise AssertionError("an oversized calendar was accepted")


def moved_launch(**changes) -> str:
    """ICS with the launch event changed: start (DTSTART value) and/or status."""
    text = ICS
    if "start" in changes:
        text = text.replace("DTSTART:20270131T010000Z\r\nDTEND:20270131T030000Z",
                            f"DTSTART:{changes['start']}\r\nDTEND:20270131T040000Z")
    if changes.get("cancelled"):
        text = text.replace("SUMMARY:Monkey SMP: Season 1 opens\r\n",
                            "SUMMARY:Monkey SMP: Season 1 opens\r\nSTATUS:CANCELLED\r\n")
    return text


def test_a_moved_event_is_edited_in_discord_once(monkeypatch):
    async def go(env):
        await env.cog.run_once()
        env.text = moved_launch(start="20270131T020000Z")
        await env.cog.run_once()
        (edit,) = env.guild.events[801].edits
        assert int(edit["start_time"].timestamp()) == LAUNCH.start + 3600
        assert L.load_record(await env.db.meta_get(L.KEY_PREFIX + LAUNCH.uid)).start == LAUNCH.start + 3600
        await env.cog.run_once()
        assert len(env.guild.events[801].edits) == 1 and len(env.guild.created) == 1
    with_env(go, monkeypatch)


def test_a_cancelled_event_is_cancelled_in_discord_once(monkeypatch):
    async def go(env):
        await env.cog.run_once()
        env.text = moved_launch(cancelled=True)
        await env.cog.run_once()
        assert env.guild.events[801].cancelled is True
        assert L.load_record(await env.db.meta_get(L.KEY_PREFIX + LAUNCH.uid)).cancelled is True
        env.guild.events[801].cancelled = False
        await env.cog.run_once()
        assert env.guild.events[801].cancelled is False and len(env.guild.created) == 1
    with_env(go, monkeypatch)


def test_a_deleted_discord_event_is_left_gone(monkeypatch):
    async def go(env):
        await env.cog.run_once()
        del env.guild.events[801]  # a moderator deleted it
        env.text = moved_launch(start="20270131T020000Z")
        await env.cog.run_once()
        assert len(env.guild.created) == 1
    with_env(go, monkeypatch)
