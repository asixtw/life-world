"""驗證正式靜態路由的 MIME 與音訊傳輸。"""

import pytest
from starlette import responses


@pytest.fixture
def no_m4a_mime(monkeypatch):
    # 在 Starlette 查詢 MIME 的位置模擬缺少 M4A 的主機。
    guess_type = responses.guess_type

    def guess_without_m4a(path):
        if str(path).lower().endswith('.m4a'):
            return None, None
        return guess_type(path)

    monkeypatch.setattr(responses, 'guess_type', guess_without_m4a)


@pytest.mark.parametrize(('path', 'expected'), [
    ('audio/login-v2.m4a', {'audio/mp4'}),
    ('audio/world-v2.m4a', {'audio/mp4'}),
    ('audio/goals-v2.m4a', {'audio/mp4'}),
    ('audio/login-ai-v1.m4a', {'audio/mp4'}),
    ('audio/login-bgm.wav', {'audio/wav', 'audio/wave'}),
    ('art/room-v1/room-furnished-v1.webp', {'image/webp'}),
    ('art/app-icon.png', {'image/png'}),
    ('app.js', {'text/javascript', 'application/javascript'}),
    ('styles.css', {'text/css'}),
    ('audio-approved.json', {'application/json'}),
])
def test_static_content_types(client, no_m4a_mime, path, expected):
    response = client.get(f'/static/{path}')

    assert response.status_code == 200
    assert response.headers['content-type'].split(';', 1)[0] in expected
    assert response.headers['x-content-type-options'] == 'nosniff'


def test_static_audio_range_and_conditional_requests(client, no_m4a_mime):
    path = '/static/audio/login-v2.m4a'
    head = client.head(path)
    partial = client.get(path, headers={'Range': 'bytes=0-3'})
    cached = client.get(path, headers={'If-None-Match': head.headers['etag']})

    assert head.status_code == 200
    assert head.content == b''
    assert partial.status_code == 206
    assert partial.headers['content-range'] == f"bytes 0-3/{head.headers['content-length']}"
    assert len(partial.content) == 4
    assert cached.status_code == 304
    assert cached.content == b''
    assert head.headers['content-type'] == partial.headers['content-type'] == 'audio/mp4'
