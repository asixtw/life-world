import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.runtime import RuntimeSettings
from conftest import guest, register


@pytest.mark.parametrize(('mode', 'guest_enabled', 'tester_enabled', 'other_enabled'), [
    (None, False, True, False),
    ('test', False, True, False),
    ('all', True, True, True),
    ('off', False, False, False),
])
def test_repeat_editor_flag(tmp_path, monkeypatch, mode, guest_enabled, tester_enabled, other_enabled):
    monkeypatch.setenv('LIFEWORLD_DB_BACKEND', 'sqlite')
    monkeypatch.setenv('LIFEWORLD_TEST_LOGIN_USERNAMES', 'fixture_tester')
    if mode is None:
        monkeypatch.delenv('LIFEWORLD_REPEAT_RULE_EDITOR', raising=False)
    else:
        monkeypatch.setenv('LIFEWORLD_REPEAT_RULE_EDITOR', mode)
    app = create_app(data_dir=tmp_path)

    with TestClient(app) as client:
        assert guest(client)['repeat_rule_editor'] is guest_enabled
        assert client.get('/api/auth/me').json()['repeat_rule_editor'] is guest_enabled
        for username, enabled in [('fixture_tester', tester_enabled), ('fixture_other', other_enabled)]:
            assert register(client, username)['repeat_rule_editor'] is enabled
            assert client.get('/api/auth/me').json()['repeat_rule_editor'] is enabled
            client.cookies.clear()
            if username == 'fixture_tester':
                login = client.post('/api/auth/login', json={'username': username, 'password': 'a-good-password-2026'})
                assert login.status_code == 200
                assert login.json()['repeat_rule_editor'] is enabled
                client.cookies.clear()
                guest(client)


def test_invalid_repeat_editor_mode(monkeypatch):
    monkeypatch.setenv('LIFEWORLD_REPEAT_RULE_EDITOR', 'on')
    with pytest.raises(ValueError, match='LIFEWORLD_REPEAT_RULE_EDITOR'):
        RuntimeSettings.from_env()
