"""Public stage-five contract; no database required for these pages."""
import re

import pytest
from flask import render_template
from app import create_app


@pytest.fixture
def public_app():
    return create_app('testing')


def test_root_renders_public_landing(public_app):
    response = public_app.test_client().get('/')
    assert response.status_code == 200
    assert 'landing-hero' in response.text
    assert 'BeaSelect' in response.text


def test_landing_content_and_real_destinations(public_app):
    with public_app.test_request_context('/'):
        html = render_template('public/landing.html')
    for section in ['id="alur"', 'id="weight-title"', 'Pendaftaran mahasiswa', 'Ruang petugas']:
        assert section in html
    for destination in ['/auth/login', '/auth/register', '/simulasi/']:
        assert f'href="{destination}"' in html
    assert 'Keputusan penerimaan tetap pada penyelenggara' in html
    assert 'Weighted Product' in html
    assert 'Decision Tree' in html
    assert 'href="#public-main"' in html
    assert 'style=' not in html
    assert not re.search(r'\son\w+=', html)
    assert 'https://' not in html


@pytest.mark.parametrize('path, fields', [('/auth/login', ['email', 'password']), ('/auth/register', ['email', 'password', 'nama', 'confirmation'])])
def test_auth_preserves_real_form(public_app, path, fields):
    html = public_app.test_client().get(path).text
    assert '/static/css/public.css' in html
    assert html.index('/static/css/app.css') < html.index('/static/css/public.css')
    assert 'name="csrf_token"' in html
    assert 'method="post"' in html
    for field in fields:
        assert f'name="{field}"' in html
        assert f'for="{field}"' in html
    assert 'data-password="password"' in html
    assert 'aria-pressed="false"' in html
    assert 'defer' in html


def test_auth_validation_keeps_entered_email_and_errors(public_app):
    client = public_app.test_client()
    html = client.get('/auth/register').text
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    assert match is not None
    token = match.group(1)
    response = client.post('/auth/register', data={'csrf_token': token, 'email': 'not-an-email', 'nama': 'A', 'password': 'short', 'confirmation': 'different'})
    assert response.status_code == 200
    assert 'Alamat email tidak valid.' in response.text
    assert 'value="not-an-email"' in response.text
    assert 'aria-invalid="true"' in response.text
    assert 'role="alert"' in response.text


def test_public_flashes_visible_and_escaped(public_app):
    client = public_app.test_client()
    with client.session_transaction() as session:
        session['_flashes'] = [('message', '<script>example</script>')]
    html = client.get('/auth/login').text
    assert '&lt;script&gt;example&lt;/script&gt;' in html
    assert '<script>example</script>' not in html


def test_public_asset_available(public_app):
    assert public_app.test_client().get('/static/css/public.css').status_code == 200
