from datetime import datetime

import pytest

from app.search.hours import (
    NEW_YORK,
    is_open_late,
    UnsupportedHours,
    hours_record,
    open_status,
    parse_opening_hours,
)

H = 60  # minutes per hour


def at(weekday: str, hhmm: str) -> datetime:
    """A New York time in the week of Mon 2026-11-23."""
    day = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].index(weekday)
    hour, minute = (int(x) for x in hhmm.split(":"))
    return datetime(2026, 11, 23 + day, hour, minute, tzinfo=NEW_YORK)


def status(raw: str, weekday: str, hhmm: str):
    return open_status(hours_record(raw, "2026-11-23"), at(weekday, hhmm))


# --- parsing (real values from the Manhattan OpenStreetMap check) ---------


def test_every_day_same_hours() -> None:
    weekly = parse_opening_hours("Mo-Su 08:30-20:00")
    assert weekly == [[[8 * H + 30, 20 * H]]] * 7


def test_no_weekday_means_every_day() -> None:
    assert parse_opening_hours("12:00-23:30") == [[[12 * H, 23 * H + 30]]] * 7


def test_closing_after_midnight_runs_into_the_next_day() -> None:
    weekly = parse_opening_hours("Mo-Su 11:00-02:00")
    assert weekly[0] == [[11 * H, 26 * H]]


def test_comma_separated_day_groups() -> None:
    weekly = parse_opening_hours(
        "Mo-We 16:00-23:00, Th,Fr 16:00-24:00, Sa 12:00-24:00, Su 12:00-22:00"
    )
    assert weekly[0] == weekly[2] == [[16 * H, 23 * H]]
    assert weekly[3] == weekly[4] == [[16 * H, 24 * H]]
    assert weekly[5] == [[12 * H, 24 * H]]
    assert weekly[6] == [[12 * H, 22 * H]]


def test_lunch_and_dinner_with_wrapping_day_range() -> None:
    weekly = parse_opening_hours("Su-Th 12:00-14:30, 17:30-22:30; Fr-Sa 17:30-23:00")
    lunch_and_dinner = [[12 * H, 14 * H + 30], [17 * H + 30, 22 * H + 30]]
    assert weekly[6] == weekly[0] == weekly[3] == lunch_and_dinner
    assert weekly[4] == weekly[5] == [[17 * H + 30, 23 * H]]


def test_later_rule_replaces_earlier_days_and_off() -> None:
    weekly = parse_opening_hours("Mo-Su 10:00-22:00; Mo off; PH off")
    assert weekly[0] == []
    assert weekly[1] == [[10 * H, 22 * H]]


def test_24_7() -> None:
    assert parse_opening_hours("24/7") == [[[0, 24 * H]]] * 7


@pytest.mark.parametrize(
    "raw",
    [
        "Mo-Fr 08:00-17:00; Jan-Mar off",  # months
        "sunrise-sunset",
        "Mo-Fr 11:00+",  # open end
        'Mo-Fr 09:00-17:00 "by appointment"',
        "Mo[1] 10:00-12:00",  # nth weekday
        "Mo-Fr 25:00-26:00",
    ],
)
def test_unsupported_values_are_not_guessed(raw: str) -> None:
    with pytest.raises(UnsupportedHours):
        parse_opening_hours(raw)
    assert hours_record(raw, "2026-11-23")["weekly"] is None
    assert open_status(hours_record(raw, "2026-11-23"), at("Mon", "12:00")) == (None, None)


# --- open / closed --------------------------------------------------------


def test_open_with_closing_time() -> None:
    assert status("Mo-Su 11:00-22:00", "Tue", "13:15") == (True, "Open now · closes 10 PM")


def test_closed_opens_later_today() -> None:
    assert status("Mo-Su 11:00-22:00", "Tue", "09:00") == (False, "Closed · opens 11 AM")


def test_closed_opens_tomorrow() -> None:
    assert status("Mo-Su 11:00-22:00", "Tue", "23:00") == (False, "Closed · opens tomorrow 11 AM")


def test_still_open_after_midnight_from_yesterday() -> None:
    assert status("Mo-Su 11:00-02:00", "Wed", "01:00") == (True, "Open now · closes 2 AM")
    assert status("Mo-Su 11:00-02:00", "Wed", "03:00") == (False, "Closed · opens 11 AM")


def test_between_lunch_and_dinner() -> None:
    raw = "Su-Th 12:00-14:30, 17:30-22:30; Fr-Sa 17:30-23:00"
    assert status(raw, "Mon", "15:00") == (False, "Closed · opens 5:30 PM")
    assert status(raw, "Mon", "12:30") == (True, "Open now · closes 2:30 PM")


def test_closed_on_a_day_off_names_the_next_day() -> None:
    raw = "Tu-Sa 11:00-21:00"
    assert status(raw, "Sun", "12:00") == (False, "Closed · opens Tue 11 AM")


def test_midnight_and_noon_labels() -> None:
    assert status("Mo-Su 12:00-24:00", "Mon", "20:00") == (True, "Open now · closes Midnight")
    assert status("Mo-Su 06:00-12:00", "Mon", "07:00") == (True, "Open now · closes Noon")


def test_open_24_hours() -> None:
    assert status("24/7", "Sat", "04:00") == (True, "Open 24 hours")


def test_late_night_straight_into_next_opening_has_no_closing_time() -> None:
    # Closes 6 AM Saturday but reopens at 6 AM: never actually closes.
    raw = "Fr 18:00-06:00; Sa 06:00-23:00"
    assert status(raw, "Fri", "23:00") == (True, "Open now")


def test_unknown_hours() -> None:
    assert open_status(None, at("Mon", "12:00")) == (None, None)
    assert open_status({"source": "osm", "raw": "x", "weekly": None}, at("Mon", "12:00")) == (None, None)


def test_open_late_means_open_until_10pm_or_later_today() -> None:
    record = lambda raw: hours_record(raw, "2026-11-23")
    assert is_open_late(record("Mo-Su 11:00-22:00"), at("Tue", "12:00")) is True
    assert is_open_late(record("Mo-Su 11:00-02:00"), at("Tue", "12:00")) is True
    assert is_open_late(record("Mo-Su 07:00-15:00"), at("Tue", "12:00")) is False
    assert is_open_late(record("Mo-Fr 07:00-23:00"), at("Sun", "12:00")) is False  # closed today
    assert is_open_late(None, at("Tue", "12:00")) is None
