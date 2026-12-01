"""Opening hours: parse OpenStreetMap's format and say whether a spot is open.

food_spots.hours holds, for spots whose hours are known:

    {"source": "osm", "raw": "Mo-Fr 11:00-22:00; Sa 12:00-23:00",
     "weekly": [[[660, 1320]], ..., []], "updated": "2026-11-23"}

"weekly" has one list per weekday (Monday first) of [open, close] in minutes
after midnight. A close past midnight runs over 1440 ("Fr 18:00-02:00" is
[1080, 1560] on Friday). "weekly" is null when the raw text uses rules this
parser doesn't handle -- then no open/closed status is shown, rather than a
guess.

OpenStreetMap's syntax is large (https://wiki.openstreetmap.org/wiki/Key:opening_hours).
This covers what restaurants overwhelmingly use: "24/7", weekday lists and
ranges ("Mo-We", "Th,Fr", wrapping "Su-Th"), several time spans per day,
"off"/"closed", rules separated by ";" (a later rule replaces earlier ones
for the days it names) and public-holiday rules, which are ignored.
Anything else -- months, week numbers, "sunrise", "+", comments -- makes the
whole value unparseable.
"""

from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")
DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MINUTES_PER_DAY = 24 * 60

Weekly = list[list[list[int]]]

_DAY = r"(?:Mo|Tu|We|Th|Fr|Sa|Su)"
_DAY_SELECTOR = rf"{_DAY}(?:-{_DAY})?(?:,{_DAY}(?:-{_DAY})?)*"
_SPAN = r"\d{1,2}:\d{2}-\d{1,2}:\d{2}"
# One "<days> <times>" group. Within a ;-rule, groups are separated by ","
# ("Mo-We 16:00-23:00, Th,Fr 16:00-24:00"), and a group's times can be
# several spans ("12:00-14:30, 17:30-22:30").
_GROUP = re.compile(
    rf"\s*(?:(?P<days>{_DAY_SELECTOR})\s+)?"
    rf"(?P<times>off|closed|24/7|{_SPAN}(?:\s*,\s*{_SPAN})*)\s*(?:,|$)"
)
_TIME_SPAN = re.compile(r"^(\d{1,2}):(\d{2})-(\d{1,2}):(\d{2})$")


class UnsupportedHours(ValueError):
    """The value uses opening_hours syntax this parser doesn't handle."""


def _days(selector: str) -> list[int]:
    days: list[int] = []
    for part in selector.split(","):
        if "-" in part:
            start, end = (DAYS.index(d) for d in part.split("-"))
            day = start
            while True:  # ranges can wrap, e.g. Su-Th
                days.append(day)
                if day == end:
                    break
                day = (day + 1) % 7
        else:
            days.append(DAYS.index(part))
    return days


def _spans(text: str) -> list[list[int]]:
    spans = []
    for part in text.split(","):
        match = _TIME_SPAN.match(part.strip())
        if not match:
            raise UnsupportedHours(f"time span {part!r}")
        h1, m1, h2, m2 = (int(g) for g in match.groups())
        start, end = h1 * 60 + m1, h2 * 60 + m2
        if start >= MINUTES_PER_DAY or m1 > 59 or m2 > 59 or end > 2 * MINUTES_PER_DAY:
            raise UnsupportedHours(f"time span {part!r}")
        if end <= start:
            end += MINUTES_PER_DAY  # closes after midnight
        spans.append([start, end])
    return spans


def parse_opening_hours(raw: str) -> Weekly:
    """OSM opening_hours text -> weekly spans. Raises UnsupportedHours."""
    text = raw.strip()
    if text == "24/7":
        return [[[0, MINUTES_PER_DAY]] for _ in DAYS]
    weekly: Weekly = [[] for _ in DAYS]
    for rule in (r.strip() for r in text.split(";")):
        if not rule:
            continue
        if rule.startswith(("PH", "SH")):
            continue  # holidays aren't tracked, so their rules are skipped
        # The days this rule names, and their spans (a later rule replaces
        # earlier ones for these days).
        named: dict[int, list[list[int]]] = {}
        position = 0
        while position < len(rule):
            group = _GROUP.match(rule, position)
            if not group or group.end() == position:
                raise UnsupportedHours(f"rule {rule!r}")
            position = group.end()
            days = _days(group["days"]) if group["days"] else list(range(7))
            times = group["times"]
            if times in ("off", "closed"):
                spans: list[list[int]] = []
            elif times == "24/7":
                spans = [[0, MINUTES_PER_DAY]]
            else:
                spans = _spans(times)
            for day in days:
                named.setdefault(day, []).extend(list(s) for s in spans)
        for day, spans in named.items():
            weekly[day] = sorted(spans)
    return weekly


def hours_record(raw: str, updated: str, source: str = "osm") -> dict:
    """What to store in food_spots.hours for an OSM opening_hours value."""
    try:
        weekly: Weekly | None = parse_opening_hours(raw)
    except (UnsupportedHours, ValueError):
        weekly = None
    return {"source": source, "raw": raw, "weekly": weekly, "updated": updated}


def _clock(minutes: int) -> str:
    """Minutes after midnight (any day) -> "9 AM", "10:30 PM", "Midnight"."""
    minutes %= MINUTES_PER_DAY
    if minutes == 0:
        return "Midnight"
    if minutes == 12 * 60:
        return "Noon"
    hour, minute = divmod(minutes, 60)
    suffix = "AM" if hour < 12 else "PM"
    hour = hour % 12 or 12
    return f"{hour} {suffix}" if minute == 0 else f"{hour}:{minute:02d} {suffix}"


def open_status(hours: dict | None, now: datetime | None = None) -> tuple[bool | None, str | None]:
    """(is_open, label) for a food_spots.hours value at `now` (New York time).

    (None, None) when hours are unknown or couldn't be parsed.
    """
    if not hours or not hours.get("weekly"):
        return None, None
    weekly: Weekly = hours["weekly"]
    now = (now or datetime.now(NEW_YORK)).astimezone(NEW_YORK)
    day, minute = now.weekday(), now.hour * 60 + now.minute

    if all(spans == [[0, MINUTES_PER_DAY]] for spans in weekly):
        return True, "Open 24 hours"

    # Open now: a span today, or yesterday's span that runs past midnight.
    current = [(s, e) for s, e in weekly[day] if s <= minute < e]
    current += [(s - MINUTES_PER_DAY, e - MINUTES_PER_DAY)
                for s, e in weekly[(day - 1) % 7] if e > MINUTES_PER_DAY and minute < e - MINUTES_PER_DAY]
    if current:
        closes = max(e for _, e in current)
        if closes >= MINUTES_PER_DAY and _opens_at(weekly, (day + 1) % 7, closes - MINUTES_PER_DAY):
            return True, "Open now"  # runs straight into tomorrow's hours
        return True, f"Open now · closes {_clock(closes)}"

    # Closed: find the next opening within a week.
    for offset in range(8):
        check_day = (day + offset) % 7
        starts = sorted(s for s, _ in weekly[check_day] if offset > 0 or s > minute)
        if starts:
            when = _clock(starts[0])
            if offset == 0:
                return False, f"Closed · opens {when}"
            if offset == 1:
                return False, f"Closed · opens tomorrow {when}"
            return False, f"Closed · opens {DAY_NAMES[check_day]} {when}"
    return False, "Closed"


def _opens_at(weekly: Weekly, day: int, minute: int) -> bool:
    return any(s <= minute < e for s, e in weekly[day])


LATE_CLOSING_MINUTES = 22 * 60  # "open late" = still open at 10 PM


def is_open_late(hours: dict | None, now: datetime | None = None) -> bool | None:
    """Whether today's hours (New York) run to 10 PM or later; None if unknown."""
    if not hours or not hours.get("weekly"):
        return None
    now = (now or datetime.now(NEW_YORK)).astimezone(NEW_YORK)
    return any(end >= LATE_CLOSING_MINUTES for _, end in hours["weekly"][now.weekday()])


def now_in_new_york() -> datetime:
    return datetime.now(NEW_YORK)
