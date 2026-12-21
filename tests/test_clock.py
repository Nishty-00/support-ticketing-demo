from datetime import datetime, timedelta, timezone

import pytest

from ticketing.clock import Clock, FixedClock, SystemClock

START = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def test_system_clock_returns_aware_utc_time():
    now = SystemClock().now()
    assert now.tzinfo is not None
    assert abs(datetime.now(timezone.utc) - now) < timedelta(seconds=5)


def test_clocks_satisfy_protocol():
    assert isinstance(SystemClock(), Clock)
    assert isinstance(FixedClock(START), Clock)


def test_fixed_clock_is_frozen_until_advanced():
    clock = FixedClock(START)
    assert clock.now() == START
    assert clock.now() == START
    assert clock.advance(hours=2, minutes=30) == START + timedelta(hours=2, minutes=30)
    assert clock.now() == START + timedelta(hours=2, minutes=30)


def test_fixed_clock_set():
    clock = FixedClock(START)
    later = START + timedelta(days=3)
    clock.set(later)
    assert clock.now() == later


def test_fixed_clock_rejects_naive_datetimes():
    with pytest.raises(ValueError):
        FixedClock(datetime(2026, 1, 1))
    clock = FixedClock(START)
    with pytest.raises(ValueError):
        clock.set(datetime(2026, 1, 2))


def test_fixed_clock_cannot_go_backwards():
    with pytest.raises(ValueError):
        FixedClock(START).advance(minutes=-1)
