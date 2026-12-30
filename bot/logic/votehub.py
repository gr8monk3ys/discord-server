"""Vote hub: the places members can support the server, and the weekly bump thanks.
Pure: no Discord, no database.

/vote lists Disboard (bumped with /bump in the bot channel; the growth cog records who
bumped and when), discord.me, top.gg and the short share link. Sundays at 17:00 local the top
three Disboard bumpers of the past week are thanked in the bot-commands channel, with no prize:
Disboard's guidelines say "You may not reward or force users to do actions in DISBOARD"
(disboard.org/site/guidelines), so bumping earns no coins. Until December 2026 it paid
300/200/100 coins; old ledger rows keep the reason "support".
"""

from dataclasses import dataclass
from typing import Iterable

import config
from logic.schedule import Weekly

DISCORD_ME_URL = "https://discord.me/chill-gamers-hq"
TOPGG_URL = ""  # the server's top.gg page; empty until the listing is approved
SHARE_URL = f"{config.SITE_URL}/join"

SUPPORT_JOB = Weekly("support", weekday=6, hour=17, minute=0)
PODIUM = 3  # bumpers thanked each Sunday; Disboard bans prizes for bumping, so there are none
MEDALS = ("🥇", "🥈", "🥉")
COMING_SOON = "Coming soon."


@dataclass(frozen=True)
class Place:
    rank: int  # 1-based
    user_id: int
    bumps: int


def link_url(url: str | None) -> str | None:
    """`url` if it is a plain https link we'd put on a button, else None (empty = not listed yet)."""
    url = (url or "").strip()
    if not url.startswith("https://") or any(c.isspace() or c in "<>()[]" for c in url) or len(url) > 200:
        return None
    return url


def next_bump_at(due: int | None, last_bump: int | None, cooldown: int) -> int | None:
    """When Disboard takes the next bump: the pending reminder time if there is one, else the
    last recorded bump plus the cooldown (the later of the two). None when no bump is known."""
    times = [t for t in (due, last_bump + cooldown if last_bump is not None else None) if t is not None]
    return max(times) if times else None


def bump_ready_text(ready_at: int | None, now: int) -> str:
    if ready_at is None or ready_at <= now:
        return "Ready now."
    return f"Ready <t:{ready_at}:R>."


def plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def my_bumps_text(week: int, month: int) -> str:
    if month <= 0:
        return "You haven't bumped yet."
    return f"Your bumps: {week} this week · {month} in the past 30 days."


def disboard_text(channel: str | None, ready_at: int | None, now: int, week: int, month: int) -> str:
    """channel: a channel mention, or None when the bot channel can't be found."""
    where = f"in {channel}" if channel else "in the bot channel"
    return "\n".join((f"Run `/bump` {where} every 2 hours. {bump_ready_text(ready_at, now)}",
                      my_bumps_text(week, month)))


def discord_me_text() -> str:
    return f"[Open our page]({DISCORD_ME_URL}) and press Bump (sign in with Discord there)."


def topgg_text(url: str | None = None) -> str:
    url = link_url(TOPGG_URL if url is None else url)
    return f"[Vote for us]({url}) every 12 hours." if url else COMING_SOON


def share_text() -> str:
    return f"Send a friend the short link: <{SHARE_URL}>"


def thanks_note() -> str:
    return (f"Every Sunday the week's top {PODIUM} Disboard bumpers are thanked in the bot channel. "
            "Disboard doesn't allow prizes for bumping, so there are none.")


def rank_bumpers(rows: Iterable[tuple[int, int, int]], limit: int = PODIUM) -> list[tuple[int, int]]:
    """rows: (user_id, bumps, last_bump_at). Most bumps first; a tie goes to whoever got there
    first (earlier last bump), then the lower id. Returns up to `limit` (user_id, bumps)."""
    ranked = sorted((r for r in rows if r[1] > 0), key=lambda r: (-r[1], r[2], r[0]))
    return [(uid, n) for uid, n, _ in ranked[:limit]]


def places(rows: Iterable[tuple[int, int, int]]) -> list[Place]:
    """The week's podium: thanked, never paid."""
    return [Place(i + 1, uid, n) for i, (uid, n) in enumerate(rank_bumpers(rows))]


def week_of(period_key: str) -> str:
    """'support:2026-W41' -> '2026-W41'."""
    return period_key.split(":", 1)[1]


def thanks_text(podium: list[Place]) -> str:
    lines = ["Thanks for keeping the server easy to find on Disboard this week.", ""]
    for p in podium:
        lines.append(f"{MEDALS[p.rank - 1]} <@{p.user_id}>  {plural(p.bumps, 'bump')}")
    lines += ["", "Want in? `/vote` shows every way to support the server."]
    return "\n".join(lines)
