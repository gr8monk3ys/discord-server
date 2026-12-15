"""Tests for logic.smpcalendar: reading the Monkey SMP season calendar and choosing what goes up."""

from datetime import datetime, timezone

import pytest

from logic import smpcalendar as L

# Two events as the Monkey SMP site publishes them (CRLF, a folded DESCRIPTION, escaped commas),
# plus the cases the parser has to skip.
ICS = (
    "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nX-WR-CALNAME:Monkey SMP Season 1\r\n"
    "BEGIN:VEVENT\r\nUID:season-1-week-01-event@monkeysmp.lscaturchio.xyz\r\n"
    "DTSTART:20270207T020000Z\r\nDURATION:PT1H\r\nSUMMARY:Monkey SMP: King of the Hill\r\n"
    "DESCRIPTION:Hold the hill outside spawn for the most time over an hour. 6 P\r\n"
    " M Pacific\\, 9 PM Eastern.\r\n"
    "LOCATION:Monkey SMP: monkeysmp.lscaturchio.xyz\r\nURL:https://playmonkeysmp.com/guide/week\r\n"
    "STATUS:CONFIRMED\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nUID:season-1-week-00-launch@monkeysmp.lscaturchio.xyz\r\n"
    "DTSTART:20270131T010000Z\r\nDTEND:20270131T030000Z\r\nSUMMARY:Monkey SMP: Season 1 opens\r\n"
    "END:VEVENT\r\n"
    "BEGIN:VEVENT\r\nUID:cancelled@x\r\nDTSTART:20270214T020000Z\r\nSUMMARY:Gone\r\nSTATUS:CANCELLED\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nUID:floating@x\r\nDTSTART:20270214T020000\r\nSUMMARY:No zone\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nDTSTART:20270214T020000Z\r\nSUMMARY:No uid\r\nEND:VEVENT\r\n"
    "END:VCALENDAR\r\n"
)


def utc(*args) -> int:
    return int(datetime(*args, tzinfo=timezone.utc).timestamp())


def test_parse_reads_the_published_shape_soonest_first():
    launch, koth, gone = L.parse(ICS)
    assert gone.cancelled and not launch.cancelled and not koth.cancelled
    assert launch.uid.startswith("season-1-week-00") and launch.name == "Monkey SMP: Season 1 opens"
    assert (launch.start, launch.end) == (utc(2027, 1, 31, 1), utc(2027, 1, 31, 3))  # DTEND wins
    assert koth.start == utc(2027, 2, 7, 2) and koth.end == koth.start + 3600  # DURATION
    assert koth.description == "Hold the hill outside spawn for the most time over an hour. 6 PM Pacific, 9 PM Eastern."
    assert koth.location == "Monkey SMP: monkeysmp.lscaturchio.xyz"
    assert koth.url == "https://playmonkeysmp.com/guide/week"


def test_parse_refuses_what_is_not_a_calendar():
    with pytest.raises(L.CalendarError):
        L.parse("<html>Not found</html>")
    with pytest.raises(L.CalendarError):
        L.parse("")



@pytest.mark.parametrize("value,secs", [("PT1H", 3600), ("PT1H30M", 5400), ("P1D", 86400), ("PT45M", 2700),
                                        ("P1W", 604800), ("PT90S", 90)])
def test_durations(value, secs):
    assert L.parse_duration(value) == secs


@pytest.mark.parametrize("bad", ["P", "PT", "1H", "PTH"])
def test_bad_durations(bad):
    with pytest.raises(L.CalendarError):
        L.parse_duration(bad)


def test_a_backwards_end_becomes_an_hour():
    ics = ("BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:a\nDTSTART:20270207T020000Z\nDTEND:20270207T010000Z\n"
           "SUMMARY:A\nEND:VEVENT\nEND:VCALENDAR\n")
    (ev,) = L.parse(ics)
    assert ev.end == ev.start + L.DEFAULT_LENGTH


def test_due_is_the_next_week_not_made_not_started():
    launch, koth, gone = L.parse(ICS)
    assert L.due([gone], set(), gone.start - 60) == []  # a cancelled one is never made
    week_before_launch = launch.start - L.AHEAD
    assert L.due([launch, koth], set(), week_before_launch - 60) == []  # too early
    assert L.due([launch, koth], set(), week_before_launch) == [launch]
    assert L.due([launch, koth], {launch.uid}, week_before_launch) == []  # made already
    assert L.due([launch, koth], set(), launch.start + 3600) == [koth]  # the launch has started
    assert L.due([launch, koth], set(), koth.start + 1) == []


def test_settings():
    assert L.read_settings({}) == L.Settings(enabled=True, url=L.DEFAULT_URL)
    assert L.read_settings({"SMP_CALENDAR": " OFF "}).enabled is False
    custom = "https://playmonkeysmp.com/monkey-smp-season-2.ics"
    assert L.read_settings({"SMP_CALENDAR_URL": custom}).url == custom
    bad = L.read_settings({"SMP_CALENDAR_URL": "http://example.com/a.ics"})
    assert bad.url == L.DEFAULT_URL and bad.problems


def test_texts_fit_discords_limits():
    long = L.CalEvent(uid="u", start=0, end=1, name="N" * 150, description="D" * 2000, location="L" * 150,
                      url="https://playmonkeysmp.com/guide")
    assert len(L.event_name(long)) == L.NAME_MAX
    assert len(L.event_description(long)) == L.DESCRIPTION_MAX
    assert len(L.event_location(long)) == L.LOCATION_MAX
    short = L.CalEvent(uid="u", start=0, end=1, name="KOTH", description="Hold it.", url="javascript:alert(1)")
    assert L.event_description(short) == "Hold it."  # only an https link is added
    assert L.event_location(short) == "Monkey SMP"
    text = L.announce_text("KOTH", "<t:1:F>", "<t:1:R>", "https://discord.com/events/1/2")
    assert "KOTH" in text and "<t:1:F>" in text and "@" not in text


def test_a_record_round_trips_and_bad_ones_read_as_none():
    launch = L.parse(ICS)[0]
    made = L.load_record(L.record(801, launch))
    assert made == L.Made(801, launch.start, launch.end, launch.name)
    assert L.load_record(L.record(801, launch, cancelled=True)).cancelled is True
    for bad in (None, "", "801", "{", '{"id": 1}'):
        assert L.load_record(bad) is None


def test_change_follows_a_moved_renamed_or_cancelled_event():
    launch = L.parse(ICS)[0]
    made = L.load_record(L.record(801, launch))
    before = launch.start - 3600
    assert L.change(made, launch, before) is None  # nothing changed
    moved = L.CalEvent(launch.uid, launch.start + 3600, launch.end + 3600, launch.name)
    assert L.change(made, moved, before) == "edit"
    renamed = L.CalEvent(launch.uid, launch.start, launch.end, "Monkey SMP: Season 1 opens late")
    assert L.change(made, renamed, before) == "edit"
    gone = L.CalEvent(launch.uid, launch.start, launch.end, launch.name, cancelled=True)
    assert L.change(made, gone, before) == "cancel"
    assert L.change(made, moved, launch.start + 1) is None  # it has started: left alone
    assert L.change(L.load_record(L.record(801, launch, cancelled=True)), gone, before) is None  # once
