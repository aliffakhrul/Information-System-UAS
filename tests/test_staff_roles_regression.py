import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import User


@pytest.fixture
def application():
    app = create_app('testing', {'WTF_CSRF_ENABLED': False})
    with app.app_context():
        db.create_all()
        for role in ('admin', 'user', 'penilai', 'pimpinan'):
            db.session.add(User(nama=role, email=f'{role}@example.test', role=role,
                               password_hash=generate_password_hash('Password-test-123'),
                               is_active=True))
        db.session.commit()
    return app


def log_in(app, role):
    client = app.test_client()
    result = client.post('/auth/login', data={
        'email': f'{role}@example.test', 'password': 'Password-test-123',
    })
    assert result.status_code == 302
    assert result.location.endswith(f'/{role}/')
    assert client.get(result.location).status_code == 200
    return client


@pytest.mark.parametrize('role,allowed,denied', [
    ('admin', ['/admin/users', '/admin/config/', '/penilai/alternatif/', '/penilai/wp/', '/laporan/', '/ml/'], ['/user/']),
    ('penilai', ['/penilai/alternatif/', '/pendaftaran/verifikasi', '/penilai/wp/', '/laporan/', '/ml/'], ['/admin/users', '/admin/config/', '/admin/insights', '/user/']),
    ('pimpinan', ['/laporan/', '/admin/insights', '/ml/'], ['/admin/users', '/admin/config/', '/penilai/alternatif/', '/penilai/wp/', '/pendaftaran/verifikasi', '/user/']),
    ('user', ['/user/', '/pendaftaran/', '/ml/prediksi'], ['/admin/users', '/penilai/alternatif/', '/laporan/', '/penilai/wp/', '/admin/insights']),
])
def test_role_matrix(application, role, allowed, denied):
    client = log_in(application, role)
    for route in allowed:
        assert client.get(route).status_code == 200, route
    for route in denied:
        assert client.get(route).status_code == 403, route


def test_pimpinan_is_read_only(application):
    client = log_in(application, 'pimpinan')
    for route in ('/ml/', '/ml/model/1/activate', '/penilai/wp/',
                  '/pendaftaran/dokumen/1/verifikasi', '/admin/users/new',
                  '/penilai/wp/hasil/1/validasi'):
        assert client.post(route).status_code == 403, route


def test_public_registration_cannot_request_staff_role(application):
    client = application.test_client()
    for role in ('admin', 'penilai', 'pimpinan'):
        assert client.post('/auth/register', data={
            'nama': 'Peserta baru', 'email': f'new-{role}@example.test',
            'password': 'Password-test-123', 'confirmation': 'Password-test-123',
            'role': role,
        }).status_code == 400


def test_migration_preserves_old_accounts_and_allows_staff(tmp_path):
    from flask_migrate import upgrade
    from sqlalchemy import text

    app = create_app('testing', {'SQLALCHEMY_DATABASE_URI': f'sqlite:///{tmp_path / "roles.db"}'})
    with app.app_context():
        upgrade(revision='1a7d3c9b2f60')
        db.session.execute(text(
            "INSERT INTO users (nama,email,password_hash,role,is_active) "
            "VALUES ('Existing','existing@example.test','hash','user',1)"
        ))
        db.session.commit()
        old_id = db.session.scalar(text("SELECT id_user FROM users WHERE email='existing@example.test'"))
        upgrade()
        assert db.session.scalar(text("SELECT id_user FROM users WHERE email='existing@example.test'")) == old_id
        assert db.session.scalar(text("SELECT role FROM users WHERE id_user=:id"), {'id': old_id}) == 'user'
        for role in ('penilai', 'pimpinan'):
            db.session.add(User(nama=role, email=f'{role}@example.test', role=role,
                                password_hash='hash', is_active=True))
        db.session.commit()
        assert db.session.scalar(text('SELECT COUNT(*) FROM users')) == 3
