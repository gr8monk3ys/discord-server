"""Monkey SMP's season calendar in Discord's Events list (rules for cogs/smpcalendar.py).

The Monkey SMP website publishes the season as an iCalendar file (one VEVENT per launch, Saturday
event and finale; `site/public/monkey-smp-season-1.ics` in gr8monk3ys/monkey-smp-server). The bot
reads it and makes each event a Discord scheduled event about a week ahead, so members can tap
Interested and Discord reminds them, with nobody having to post it by hand.

Pure functions only: parsing, which events are due, and the texts. No Discord I/O, no network.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone

# The published Season 1 calendar. A raw GitHub address, because the repo is public and its main
# branch is what the website deploys; SMP_CALENDAR_URL points at another copy (a later season).
DEFAULT_URL = ("https://raw.githubusercontent.com/gr8monk3ys/monkey-smp-server/main/"
               "site/public/monkey-smp-season-1.ics")
CHECK_EVERY = 30 * 60  # seconds between reads of the calendar
AHEAD = 7 * 24 * 3600  # an event goes into Discord this long before it starts
MAX_BYTES = 256 * 1024  # a calendar bigger than this is refused
DEFAULT_LENGTH = 60 * 60  # an event with no DURATION or DTEND lasts an hour
KEY_PREFIX = "smpcalendar:"  # meta key per calendar UID: the Discord event made for it

# Discord's own limits on a scheduled event
NAME_MAX = 100
DESCRIPTION_MAX = 1000
LOCATION_MAX = 100

OFF = {"off", "0", "false", "no"}


@dataclass(frozen=True)
class Settings:
    enabled: bool
    url: str
    problems: tuple[str, ...] = field(default=())


def read_settings(environ: Mapping[str, str]) -> Settings:
    """SMP_CALENDAR=off runs nothing; SMP_CALENDAR_URL replaces the default address (https only)."""
    enabled = str(environ.get("SMP_CALENDAR") or "on").strip().lower() not in OFF
    url = str(environ.get("SMP_CALENDAR_URL") or "").strip()
    problems: list[str] = []
    if url and (not url.startswith("https://") or any(c.isspace() for c in url)):
        problems.append("SMP_CALENDAR_URL must be an https:// address; using the Season 1 calendar")
        url = ""
    return Settings(enabled=enabled, url=url or DEFAULT_URL, problems=tuple(problems))


@dataclass(frozen=True)
class CalEvent:
    uid: str
    start: int  # unix seconds
    end: int
    name: str
    description: str = ""
    location: str = ""
    url: str = ""


class CalendarError(ValueError):
    """The text is not a calendar we can read."""


def unfold(text: str) -> list[str]:
    """RFC 5545 lines: CRLF or LF, and a line that starts with a space or tab continues the last."""
    out: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line[:1] in (" ", "\t") and out:
            out[-1] += line[1:]
        elif line:
            out.append(line)
    return out


def unescape(value: str) -> str:
    return re.sub(r"\\([\\;,nN])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), value)


def parse_time(value: str) -> int:
    """A DTSTART or DTEND in UTC (`20270131T010000Z`). Floating and zoned times are refused, since
    the bot can't know their zone; the Monkey SMP calendar writes every time in UTC."""
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z", value.strip())
    if not m:
        raise CalendarError(f"not a UTC time: {value!r}")
    y, mo, d, h, mi, s = (int(x) for x in m.groups())
    return int(datetime(y, mo, d, h, mi, s, tzinfo=timezone.utc).timestamp())


def parse_duration(value: str) -> int:
    """`PT1H`, `PT1H30M`, `P1D`, `PT45M`: seconds."""
    m = re.fullmatch(r"P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value.strip())
    if not m or value.strip() in ("P", "PT"):
        raise CalendarError(f"not a duration: {value!r}")
    w, d, h, mi, s = (int(x) if x else 0 for x in m.groups())
    return (((w * 7 + d) * 24 + h) * 60 + mi) * 60 + s


def parse(text: str) -> list[CalEvent]:
    """Every readable VEVENT, soonest first. A VEVENT without a UID, a summary or a UTC start, or one
    marked CANCELLED, is left out; a calendar with no VCALENDAR at all is an error."""
    lines = unfold(text)
    if not lines or lines[0].strip().upper() != "BEGIN:VCALENDAR":
        raise CalendarError("not an iCalendar file")
    events: list[CalEvent] = []
    props: dict[str, str] | None = None
    for line in lines:
        name, sep, value = line.partition(":")
        if not sep:
            continue
        key = name.split(";", 1)[0].strip().upper()
        if key == "BEGIN" and value.strip().upper() == "VEVENT":
            props = {}
        elif key == "END" and value.strip().upper() == "VEVENT":
            if props is not None:
                ev = _event(props)
                if ev is not None:
                    events.append(ev)
            props = None
        elif props is not None and key not in props:
            props[key] = value
    return sorted(events, key=lambda e: (e.start, e.uid))


def _event(props: Mapping[str, str]) -> CalEvent | None:
    uid = props.get("UID", "").strip()
    name = unescape(props.get("SUMMARY", "")).strip()
    if not uid or not name or props.get("STATUS", "").strip().upper() == "CANCELLED":
        return None
    try:
        start = parse_time(props.get("DTSTART", ""))
        if "DTEND" in props:
            end = parse_time(props["DTEND"])
        elif "DURATION" in props:
            end = start + parse_duration(props["DURATION"])
        else:
            end = start + DEFAULT_LENGTH
    except CalendarError:
        return None
    if end <= start:
        end = start + DEFAULT_LENGTH
    return CalEvent(uid=uid, start=start, end=end, name=name,
                    description=unescape(props.get("DESCRIPTION", "")).strip(),
                    location=unescape(props.get("LOCATION", "")).strip(),
                    url=props.get("URL", "").strip())


def due(events: Iterable[CalEvent], made: set[str], now: int, ahead: int = AHEAD) -> list[CalEvent]:
    """The events to put in Discord now: not made yet, not started, and starting within `ahead`."""
    return [e for e in events if e.uid not in made and now < e.start <= now + ahead]


def clip(text: str, limit: int) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def event_name(ev: CalEvent) -> str:
    return clip(ev.name, NAME_MAX)


def event_description(ev: CalEvent) -> str:
    """The calendar's own description, then where to read more. Plain text: Discord shows it as is."""
    parts = [ev.description] if ev.description else []
    if ev.url.startswith("https://"):
        parts.append(f"More: {ev.url}")
    return clip("\n\n".join(parts), DESCRIPTION_MAX)


def event_location(ev: CalEvent) -> str:
    return clip(ev.location or "Monkey SMP", LOCATION_MAX)


def announce_text(name: str, start_tag: str, relative_tag: str, event_url: str) -> str:
    """The one line in announcements when an event goes up. `name` is already escaped markdown;
    the tags are Discord timestamps, so every member reads their own time."""
    return (f"📅 Coming up on Monkey SMP: **{name}**, {start_tag} ({relative_tag}). "
            f"Tap Interested and Discord reminds you when it starts: {event_url}")
