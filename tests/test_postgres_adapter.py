"""不取 ADC 的 adapter 邊界測試；實際 SQL／交易另在 PG18 驗證。"""
from dataclasses import replace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.errors import DomainError
from app.main import create_app
from app.postgres import PostgresDatabase
from app.runtime import RuntimeSettings


def test_connector_is_lazy_private_adc_and_failure_is_sanitized(tmp_path):
    factory = Mock(side_effect=RuntimeError('sensitive ADC detail'))
    settings = RuntimeSettings(backend='postgresql', connection_mode='cloud_sql',
                               db_password='synthetic-secret', instance_connection_name='local:test:synthetic')
    database = PostgresDatabase(settings, connector_factory=factory)
    app = create_app(data_dir=tmp_path, database=database)
    factory.assert_not_called()  # factory／startup 不取憑證、不連 DB、不做 DDL。
    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get('/health').status_code == 200
        factory.assert_not_called()
        assert client.get('/ready').status_code == 503
        response = client.post('/api/auth/guest')
        assert response.status_code == 503
        assert 'sensitive' not in response.text
    assert factory.call_args.kwargs['ip_type'] == 'private'
    assert factory.call_args.kwargs['refresh_strategy'] == 'lazy'
    assert not list(tmp_path.glob('*.sqlite*'))


def test_tcp_tls_cannot_be_disabled_for_remote_address(monkeypatch):
    monkeypatch.setenv('LIFEWORLD_DB_BACKEND','postgresql')
    monkeypatch.setenv('LIFEWORLD_DB_PASSWORD','synthetic')
    monkeypatch.setenv('LIFEWORLD_DB_HOST','10.129.0.3')
    monkeypatch.setenv('LIFEWORLD_PG_TLS','disable')
    with pytest.raises(ValueError, match='TLS'):
        RuntimeSettings.from_env()


def test_https_cookie_origin_csrf_and_hosts(tmp_path):
    settings = RuntimeSettings(secure_cookies=True, trusted_hosts=('api.example.test',),
                               external_origin='https://api.example.test')
    with TestClient(create_app(data_dir=tmp_path, settings=settings), base_url='https://api.example.test') as client:
        guest = client.post('/api/auth/guest')
        cookie = guest.headers['set-cookie'].lower()
        for flag in ('secure','httponly','samesite=strict'):
            assert flag in cookie
        data = {'name':'合成','bio':'測試','timezone':'UTC'}
        assert client.put('/api/profile',json=data).status_code == 403
        client.headers['X-CSRF-Token'] = guest.json()['csrf_token']
        assert client.put('/api/profile',json=data,headers={'Origin':'https://evil.example'}).status_code == 403
        assert client.put('/api/profile',json=data,headers={'Origin':'https://api.example.test'}).status_code == 200
        assert 'access-control-allow-origin' not in client.get('/health',headers={'Origin':'https://evil.example'}).headers
        assert client.get('/health',headers={'Host':'evil.example'}).status_code == 400
    assert 'synthetic-secret' not in repr(replace(settings,db_password='synthetic-secret'))


def test_remote_tcp_defaults_allow_neon_cold_start(monkeypatch):
    monkeypatch.setenv('LIFEWORLD_DB_BACKEND', 'postgresql')
    monkeypatch.setenv('LIFEWORLD_DB_PASSWORD', 'synthetic')
    monkeypatch.setenv('LIFEWORLD_PG_CONNECTION', 'tcp')
    monkeypatch.setenv('LIFEWORLD_DB_HOST', 'ep-example.ap-southeast-1.aws.neon.tech')
    settings = RuntimeSettings.from_env()
    assert settings.connect_timeout == 20
    assert settings.connect_attempts == 4
    assert settings.pg_tls == 'auto'


def test_local_tcp_keeps_short_connect_timeout(monkeypatch):
    monkeypatch.setenv('LIFEWORLD_DB_BACKEND', 'postgresql')
    monkeypatch.setenv('LIFEWORLD_DB_PASSWORD', 'synthetic')
    monkeypatch.setenv('LIFEWORLD_PG_CONNECTION', 'tcp')
    monkeypatch.setenv('LIFEWORLD_DB_HOST', '127.0.0.1')
    settings = RuntimeSettings.from_env()
    assert settings.connect_timeout == 5
    assert settings.connect_attempts == 1


def test_connect_retry_env_overrides_defaults(monkeypatch):
    monkeypatch.setenv('LIFEWORLD_DB_BACKEND', 'postgresql')
    monkeypatch.setenv('LIFEWORLD_DB_PASSWORD', 'synthetic')
    monkeypatch.setenv('LIFEWORLD_PG_CONNECTION', 'tcp')
    monkeypatch.setenv('LIFEWORLD_DB_HOST', 'ep-example.ap-southeast-1.aws.neon.tech')
    monkeypatch.setenv('LIFEWORLD_DB_CONNECT_TIMEOUT', '12')
    monkeypatch.setenv('LIFEWORLD_DB_CONNECT_ATTEMPTS', '2')
    settings = RuntimeSettings.from_env()
    assert settings.connect_timeout == 12
    assert settings.connect_attempts == 2


def test_tcp_connect_retries_then_succeeds(monkeypatch):
    settings = RuntimeSettings(backend='postgresql', connection_mode='tcp', db_password='synthetic',
                               db_host='ep-example.ap-southeast-1.aws.neon.tech', connect_timeout=1,
                               connect_attempts=3)
    database = PostgresDatabase(settings)
    raw = Mock()
    cursor = Mock()
    raw.cursor.return_value = cursor
    cursor.fetchone.return_value = ['180006']
    calls = {'n': 0}

    def connect(**kwargs):
        calls['n'] += 1
        assert kwargs['timeout'] == 1
        assert kwargs['application_name'] == 'lifeworld-api'
        if calls['n'] == 1:
            raise TimeoutError('connection timed out')
        return raw

    monkeypatch.setattr('app.postgres.driver.connect', connect)
    monkeypatch.setattr('app.postgres.time.sleep', lambda _seconds: None)
    opened = database._open()
    assert opened is raw
    assert calls['n'] == 2


def test_tcp_connect_does_not_retry_password_error(monkeypatch):
    settings = RuntimeSettings(backend='postgresql', connection_mode='tcp', db_password='synthetic',
                               db_host='ep-example.ap-southeast-1.aws.neon.tech', connect_timeout=1,
                               connect_attempts=4)
    database = PostgresDatabase(settings)
    calls = {'n': 0}

    def connect(**kwargs):
        calls['n'] += 1
        raise Exception({'C': '28P01', 'M': 'password authentication failed'})

    monkeypatch.setattr('app.postgres.driver.connect', connect)
    monkeypatch.setattr('app.postgres.time.sleep', lambda _seconds: None)
    with pytest.raises(Exception, match='password authentication failed'):
        database._open()
    assert calls['n'] == 1
