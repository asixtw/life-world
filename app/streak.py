"""依已確認的正式經歷推算每日連續紀錄與 Lumi 心情。"""

from datetime import date, datetime, timedelta
from typing import Iterable, Mapping, Optional, TypedDict
from zoneinfo import ZoneInfo


MAX_FREEZES = 2
REFILL_DAYS = 7
REPAIR_DAYS = 3


class StreakState(TypedDict):
    current: int
    best: int
    freezes_left: int
    today_done: bool
    last_record_date: Optional[str]
    repairable_dates: list[str]
    repairable_streaks: dict[str, int]


def _replay(
    completed: set[date], today: date,
) -> tuple[int, int, int, set[date]]:
    current = best = consecutive = 0
    freezes = MAX_FREEZES
    frozen_days: set[date] = set()
    previous = None

    # 今天作為最後的界線，即使尚未完成也只結算到昨天。
    for day in sorted(completed | {today}):
        if previous is not None:
            missed = (day - previous).days - 1
            if missed:
                consecutive = 0
                covered = min(missed, freezes)
                frozen_days.update(previous + timedelta(days=i) for i in range(1, covered + 1))
                freezes -= covered
                if missed > covered:
                    current = 0

        if day in completed:
            current += 1
            best = max(best, current)
            # 凍結保住已累積的天數，回補仍需要連續七天實際完成。
            consecutive += 1
            if consecutive == REFILL_DAYS:
                freezes = min(MAX_FREEZES, freezes + 1)
                consecutive = 0
        previous = day

    return current, best, freezes, frozen_days


def calculate_streak(
    timezone_name: str, today: date, experiences: Iterable[Mapping[str, str]],
) -> StreakState:
    zone = ZoneInfo(timezone_name)
    completed: set[date] = set()
    last_record: Optional[date] = None
    for experience in experiences:
        occurred = datetime.fromisoformat(experience['occurred_at']).astimezone(zone).date()
        confirmed = datetime.fromisoformat(experience['created_at']).astimezone(zone).date()
        if occurred > today or confirmed > today:
            continue
        last_record = max(last_record, occurred) if last_record is not None else occurred
        if 0 <= (confirmed - occurred).days <= REPAIR_DAYS:
            completed.add(occurred)

    current, best, freezes, frozen_days = _replay(completed, today)
    repairable: dict[str, int] = {}
    # 首次完成才開始追蹤漏記，因此更早的日期不提示補回。
    if completed:
        first, end = min(completed).toordinal(), today.toordinal()
        for ordinal in range(max(first, end - REPAIR_DAYS), end):
            day = date.fromordinal(ordinal)
            if day in completed or day in frozen_days:
                continue
            # 逐日假設補回，只有能提高目前連續天數的日期才有補回提示。
            repaired_current, _, _, _ = _replay(completed | {day}, today)
            if repaired_current > current:
                repairable[day.isoformat()] = repaired_current

    return {
        'current': current,
        'best': best,
        'freezes_left': freezes,
        'today_done': today in completed,
        'last_record_date': last_record.isoformat() if last_record is not None else None,
        'repairable_dates': list(repairable),
        'repairable_streaks': repairable,
    }


def lumi_mood(today: date, last_record_date: Optional[str]) -> dict[str, str]:
    if last_record_date == today.isoformat():
        return {'mood': 'happy', 'message': '今天做得很好，我也長大了一點。'}
    if last_record_date is not None and (today - date.fromisoformat(last_record_date)).days >= 2:
        return {'mood': 'missing_you', 'message': '好幾天沒見了，我在這裡等你。記一筆就好。'}
    return {'mood': 'calm', 'message': '今天也一起完成一件事吧。'}
