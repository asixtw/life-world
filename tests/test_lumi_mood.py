from datetime import date

import pytest

from app.streak import lumi_mood


@pytest.mark.parametrize(('last_record_date', 'mood', 'message'), [
    ('2026-11-10', 'happy', '今天做得很好，我也長大了一點。'),
    ('2026-11-09', 'calm', '今天也一起完成一件事吧。'),
    (None, 'calm', '今天也一起完成一件事吧。'),
    ('2026-11-08', 'missing_you', '好幾天沒見了，我在這裡等你。記一筆就好。'),
])
def test_lumi_mood(last_record_date, mood, message):
    assert lumi_mood(date(2026, 11, 10), last_record_date) == {
        'mood': mood, 'message': message,
    }
