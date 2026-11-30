"""第一方上手事件，與正式世界資料分開保存。"""
import json
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile
from typing import Literal, Optional
from uuid import UUID

from pydantic import Field, StrictInt

from .errors import require
from .schemas import Model


class OnboardingEvent(Model):
    event: Literal['landing', 'start', 'first_confirmed']
    session_id: UUID
    elapsed_ms: Optional[StrictInt] = Field(default=None, ge=0, le=2**53-1)


class OnboardingMetrics:
    def __init__(self, data_dir):
        self.directory = Path(data_dir) / 'onboarding-metrics'

    def record(self, data, now, owner=None):
        session = str(data.session_id)
        event = data.event
        require((event == 'first_confirmed') == (data.elapsed_ms is not None),
                422, 'invalid_elapsed', '請檢查上手計時欄位。')
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if event != 'landing':
            previous = 'landing' if event == 'start' else 'start'
            path = self.directory / f'{session}.{previous}.json'
            require(path.is_file(), 409, 'missing_onboarding_event', '尚未收到前一步的上手事件。')
            if event == 'first_confirmed':
                require(json.loads(path.read_text())['owner_id'] == owner, 409,
                        'onboarding_owner_mismatch', '目前工作階段與上手事件不符。')

        payload = {'event': event, 'time': now.isoformat(), 'session_id': session}
        if owner is not None:
            payload['owner_id'] = owner
        if data.elapsed_ms is not None:
            payload['elapsed_ms'] = data.elapsed_ms

        target = self.directory / f'{session}.{event}.json'
        # 完整寫入後才公開檔案。跨工作程序重送時，第一筆事件保留。
        with NamedTemporaryFile(mode='w', dir=self.directory) as pending:
            json.dump(payload, pending)
            pending.flush()
            try:
                target.hardlink_to(pending.name)
            except FileExistsError:
                return
        # 本機日誌保留事件時間及耗時，識別碼只存在受限資料目錄。
        print(json.dumps({key: value for key, value in payload.items()
                          if key not in ('owner_id', 'session_id')}), flush=True)

    def summary(self):
        counts = {event: 0 for event in ('landing', 'start', 'first_confirmed')}
        elapsed = []
        for path in self.directory.glob('*.json'):
            row = json.loads(path.read_text())
            counts[row['event']] += 1
            if row['event'] == 'first_confirmed':
                elapsed.append(row['elapsed_ms'])
        # 落地但未開始的工作階段仍納入分母。
        return {**counts, 'median_elapsed_ms': median(elapsed) if elapsed else None,
                'completion_rate': counts['first_confirmed'] / counts['landing'] if counts['landing'] else None}
