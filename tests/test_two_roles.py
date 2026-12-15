import re

from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import User


def csrf_token(client, path):
    page = client.get(path)
    return re.search(r'name="csrf_token"[^>]+value="([^"]+)"', page.text)[1]


def test_admin_and_user_workflows():
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        db.session.add(User(nama='Petugas', email='admin@example.test', role='admin',
                            password_hash=generate_password_hash('local-password-42'), is_active=True))
        db.session.commit()

    admin = app.test_client()
    user = app.test_client()
    registration = dict(nama='Peserta', email='user@example.test', password='local-password-42',
                        confirmation='local-password-42')
    assert user.post('/auth/register', data=dict(
        registration, csrf_token=csrf_token(user, '/auth/register'), role='admin',
    )).status_code == 400
    assert user.post('/auth/register', data=dict(
        registration, csrf_token=csrf_token(user, '/auth/register'),
    )).status_code == 302

    for client, email, target in [(admin, 'admin@example.test', '/admin/'),
                                  (user, 'user@example.test', '/user/')]:
        response = client.post('/auth/login', data=dict(
            email=email, password='local-password-42', csrf_token=csrf_token(client, '/auth/login'),
        ))
        assert response.location.endswith(target)
        assert client.get(target).status_code == 200

    for path in ('/admin/users', '/admin/config/', '/penilai/alternatif/',
                 '/penilai/preprocessing/', '/pendaftaran/verifikasi', '/penilai/wp/', '/ml/', '/laporan/'):
        assert admin.get(path).status_code == 200, path
        assert user.get(path).status_code == 403, path

    for path in ('/pendaftaran/', '/ml/prediksi'):
        assert user.get(path).status_code == 200, path
    assert 'value="penilai"' not in admin.get('/admin/users').text
    assert 'value="pimpinan"' not in admin.get('/admin/users').text
