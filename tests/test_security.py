import pytest
from flask import Flask
from app import create_app
from app.extensions import csrf, db


@pytest.fixture
def app():
    return create_app('testing')


@pytest.mark.parametrize('path', ['/admin/', '/penilai/', '/pimpinan/', '/mahasiswa/'])
def test_role_boundaries_require_login(app, path):
    response = app.test_client().get(path)
    assert response.status_code == 302
    assert '/auth/login' in response.location


def test_auth_is_explicitly_unavailable(app):
    assert app.test_client().get('/auth/login').status_code == 503


def test_health_does_not_claim_database_readiness(app):
    response = app.test_client().get('/health')
    assert response.status_code == 200
    assert response.json['database'] == 'not_checked'


def test_csrf_rejects_unprotected_post(app):
    @app.post('/test-only-submit')
    def submit():
        return 'saved'
    assert app.test_client().post('/test-only-submit').status_code == 400


def test_csrf_accepts_valid_token(app):
    from flask_wtf.csrf import generate_csrf
    @app.get('/test-only-token')
    def token():
        return generate_csrf()
    @app.post('/test-only-submit')
    def submit():
        return 'saved'
    client = app.test_client()
    value = client.get('/test-only-token').text
    assert client.post('/test-only-submit', data={'csrf_token': value}).status_code == 200


def test_error_does_not_expose_environment(app):
    response = app.test_client().get('/missing')
    assert response.status_code == 404
    assert 'SECRET_KEY' not in response.text
    assert 'mysql+pymysql' not in response.text
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert "default-src 'self'" in response.headers['Content-Security-Policy']


def test_security_cookie_defaults(app):
    assert app.config['SESSION_COOKIE_HTTPONLY']
    assert app.config['SESSION_COOKIE_SAMESITE'] == 'Lax'
    assert app.config['WTF_CSRF_ENABLED']


def test_factory_instances_are_isolated():
    a, b = create_app('testing'), create_app('testing')
    assert a is not b
    assert a.config['SECRET_KEY'] != b.config['SECRET_KEY']
    with a.app_context():
        assert not db.metadata.tables


def test_environment_variables(monkeypatch):
    monkeypatch.setenv('SECRET_KEY', 'test-only-not-an-operational-secret')
    monkeypatch.setenv('DB_PASSWORD', 'test@:/password')
    monkeypatch.setenv('DB_NAME', 'beaselect_test_config')
    app = create_app('development')
    assert app.config['SECRET_KEY'] == 'test-only-not-an-operational-secret'
    url = app.config['SQLALCHEMY_DATABASE_URI']
    assert url.password == 'test@:/password'
    assert url.database == 'beaselect_test_config'


def test_invalid_environment_rejected():
    with pytest.raises(ValueError):
        create_app('unknown')


def test_database_cli_failure_is_sanitized(app):
    app = create_app('testing', {'SQLALCHEMY_DATABASE_URI': 'mysql+pymysql://invalid:invalid@127.0.0.1:1/not_real', 'SQLALCHEMY_ENGINE_OPTIONS': {'connect_args': {'connect_timeout': 1}}})
    result = app.test_cli_runner().invoke(args=['check-db'])
    assert result.exit_code != 0
    assert 'Koneksi SQL gagal' in result.output
    assert 'invalid:' not in result.output


@pytest.mark.parametrize('path', ['/static/css/app.css', '/static/js/app.js'])
def test_assets_available(app, path):
    assert app.test_client().get(path).status_code == 200
