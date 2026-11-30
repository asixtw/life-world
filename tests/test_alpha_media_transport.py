"""媒體路由與 JSON 護欄分離；只驗證傳輸，不冒稱真實辨識。"""
import asyncio
from app.auth_rate_limit import AlphaBodyLimit
from app.media import MediaBodyLimit


def exchange(path, chunks, limit=200000):
    received=[];sent=[]
    async def app(scope,receive,send):
        while True:
            event=await receive();received.append(event)
            if not event.get('more_body'):break
        await send({'type':'http.response.start','status':200,'headers':[]})
        await send({'type':'http.response.body','body':b'ok'})
    events=[{'type':'http.request','body':part,'more_body':i<len(chunks)-1} for i,part in enumerate(chunks)]
    async def receive():return events.pop(0)
    async def send(event):sent.append(event)
    asyncio.run(AlphaBodyLimit(MediaBodyLimit(app,limit,evidence_max_bytes=limit))(
        {'type':'http','path':path,'method':'POST'},receive,send))
    return received,sent


def test_audio_over_json_limit_reaches_media_handler():
    received,sent=exchange('/api/media/recognize',[b'a'*40000,b'b'*40000])
    assert sent[0]['status']==200
    # 不先合併整個媒體本文，保留 ASGI 串流分段供 multipart 暫存。
    assert [len(e['body']) for e in received]==[40000,40000]


def test_json_limit_remains_strict():
    _,sent=exchange('/api/goals',[b'a'*70000])
    assert sent[0]['status']==413


def test_media_limit_still_rejects_chunked_overflow():
    _,sent=exchange('/api/media/recognize',[b'a'*40000,b'b'*40000],limit=70000)
    assert sent[0]['status']==413


def test_goal_evidence_uses_bounded_multipart_transport():
    path = '/api/goals/goal-id/evidence'
    received, sent = exchange(path, [b'a' * 40000, b'b' * 40000])
    assert sent[0]['status'] == 200
    assert [len(event['body']) for event in received] == [40000, 40000]
    _, sent = exchange(path, [b'a' * 40000, b'b' * 40000], limit=70000)
    assert sent[0]['status'] == 413
    assert b'upload_too_large' in sent[1]['body']


def test_alpha_accepts_jpeg_above_json_limit_and_full_unicode_note(tmp_path):
    from datetime import datetime, timezone
    from io import BytesIO
    import json

    from fastapi.testclient import TestClient
    from PIL import Image

    from app.main import create_app
    from app.runtime import RuntimeSettings
    from conftest import onboard

    settings = RuntimeSettings(access_mode='public_alpha', auth_rate_enabled=True,
                               auth_rate_secret='synthetic-only-key-' * 3, auth_source_mode='direct')
    app = create_app(tmp_path, settings=settings, clock=lambda: datetime(2026, 10, 27, tzinfo=timezone.utc))
    with TestClient(app, client=('127.0.0.1', 50000)) as client:
        _, goal = onboard(client)
        image = BytesIO()
        Image.effect_noise((960, 640), 50).convert('RGB').save(image, 'JPEG', quality=82)
        assert 65536 < image.tell() < 500 * 1024
        response = client.post('/api/goals/' + goal['id'] + '/evidence',
                               files={'file': ('photo.jpg', image.getvalue(), 'image/jpeg')})
        assert response.status_code == 201, response.text
        assert client.get('/api/evidence/' + response.json()['id']).content == image.getvalue()

        note = client.post('/api/notes', json={'content': '原文'}).json()
        path = '/api/notes/' + note['id']
        # 相容會跳脫非 ASCII 的呼叫端，包含每字 12 bytes 的代理對。
        edited = client.patch(path, content=json.dumps({'content': '🌱' * 20000}),
                              headers={'Content-Type': 'application/json'})
        assert edited.status_code == 200, edited.text
        assert edited.json()['content'] == '🌱' * 20000
        assert client.delete(path).status_code == 204
