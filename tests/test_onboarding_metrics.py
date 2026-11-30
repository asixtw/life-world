import json
from uuid import uuid4

from conftest import guest


def test_onboarding_metrics_count_abandonment_and_deduplicate(client, tmp_path, capsys):
    endpoint = '/api/onboarding/events'
    summary = '/api/onboarding/summary'
    abandoned, started, completed = [str(uuid4()) for _ in range(3)]

    def event(name, session, **fields):
        return client.post(endpoint, json={'event': name, 'session_id': session, **fields})

    assert client.get(summary).status_code == 401
    assert event('start', started).status_code == 401
    assert event('landing', abandoned, raw_text='private').status_code == 422
    for session in (abandoned, started, completed):
        assert event('landing', session).status_code == 204
    guest(client)
    assert event('first_confirmed', completed, elapsed_ms=40000).status_code == 409
    for session in (started, completed):
        assert event('start', session).status_code == 204
    assert event('first_confirmed', completed, elapsed_ms=40000).status_code == 204
    assert event('first_confirmed', completed, elapsed_ms=90000).status_code == 204
    assert client.get(summary).json() == {
        'landing': 3, 'start': 2, 'first_confirmed': 1,
        'median_elapsed_ms': 40000, 'completion_rate': 1 / 3,
    }
    directory = tmp_path / 'onboarding-metrics'
    rows = [json.loads(path.read_text()) for path in directory.glob('*.json')]
    assert len(rows) == 6
    assert all(set(row) <= {'event', 'time', 'session_id', 'owner_id', 'elapsed_ms'} for row in rows)
    logged = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len(logged) == len(rows)
    assert all(set(row) <= {'event', 'time', 'elapsed_ms'} for row in logged)
