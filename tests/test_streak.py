from datetime import date

import pytest

from app.streak import calculate_streak


def record(day, confirmed_day=None):
    return {
        'occurred_at': f'2026-11-{day:02}T09:00:00+08:00',
        'created_at': f'2026-11-{confirmed_day or day:02}T10:00:00+08:00',
    }


def streak(today, records):
    return calculate_streak('Asia/Taipei', date(2026, 11, today), records)


def test_no_records():
    assert streak(10, []) == {
        'current': 0, 'best': 0, 'freezes_left': 2, 'today_done': False,
        'last_record_date': None, 'repairable_dates': [], 'repairable_streaks': {},
    }


def test_same_local_day_is_counted_once_across_utc_midnight():
    records = [record(2), {
        'occurred_at': '2026-11-01T16:30:00+00:00',
        'created_at': '2026-11-01T17:30:00+00:00',
    }]
    result = streak(2, records)
    assert result['current'] == result['best'] == 1
    assert result['today_done'] is True
    assert result['last_record_date'] == '2026-11-02'


def test_pending_today_does_not_spend_a_freeze():
    result = streak(2, [record(1)])
    assert result['current'] == 1
    assert result['today_done'] is False
    assert result['freezes_left'] == 2


def test_freeze_bridges_one_day_without_adding_to_streak():
    result = streak(3, [record(1), record(3)])
    assert result['current'] == 2
    assert result['freezes_left'] == 1
    assert result['repairable_dates'] == []


@pytest.mark.parametrize(('today', 'days', 'freezes'), [
    (8, [1, *range(3, 9)], 1),
    (9, [1, *range(3, 10)], 2),
    (21, list(range(1, 22)), 2),
])
def test_freeze_refill_requires_seven_completed_days_and_caps_at_two(today, days, freezes):
    assert streak(today, [record(day) for day in days])['freezes_left'] == freezes


def test_no_freezes_reset_current_but_keep_best():
    result = streak(7, [record(1), record(2), record(3)])
    assert result['current'] == 0
    assert result['best'] == 3
    assert result['freezes_left'] == 0
    assert result['repairable_dates'] == ['2026-11-06']


@pytest.mark.parametrize(('confirmed_day', 'current', 'last_record_date'), [
    (8, 7, '2026-11-09'),
    (9, 4, '2026-11-09'),
])
def test_backfill_cutoff_counts_local_calendar_days(confirmed_day, current, last_record_date):
    records = [record(day) for day in (1, 4, 6, 7, 8, 9)]
    records.append(record(5, confirmed_day))
    assert streak(9, records)['current'] == current
    assert streak(9, records)['last_record_date'] == last_record_date


def test_late_record_remains_last_record_even_when_ineligible_for_streak():
    result = streak(9, [record(5, 9)])
    assert result['current'] == result['best'] == 0
    assert result['last_record_date'] == '2026-11-05'


def test_repairable_dates_exclude_frozen_days_and_repairs_that_do_not_hold():
    result = streak(6, [record(1)])
    # 4 日即使補回，5 日仍會使連續歸零。補 5 日能重啟連續紀錄。
    assert result['repairable_dates'] == ['2026-11-05']
    assert result['repairable_streaks'] == {'2026-11-05': 1}
