"""User administration regressions; all persistence uses the rollback test DB."""
import pytest
from sqlalchemy import select, update
from werkzeug.security import check_password_hash
from test_mariadb import app, user, login, token
from app.extensions import db
from app.models import User


def test_create_normalizes_and_hashes(app):
    from app.services.user_service import create_user
    created = create_user('  Nama Pengguna  ', '  NEW-USER@Test.Invalid ', 'Secure-test-123', 'penilai', False)
    db.session.flush()
    assert created.nama == 'Nama Pengguna'
    assert created.email == 'new-user@test.invalid'
    assert created.role == 'penilai' and not created.is_active
    assert created.password_hash != 'Secure-test-123'
    assert check_password_hash(created.password_hash, 'Secure-test-123')


@pytest.mark.parametrize('role', ['admin', 'penilai', 'pimpinan', 'mahasiswa'])
@pytest.mark.parametrize('active', [True, False])
def test_create_roles_and_status(app, role, active):
    from app.services.user_service import create_user
    created = create_user('Nama Uji', 'role@test.invalid', 'Secure-test-123', role, active)
    db.session.flush()
    assert created.role == role and created.is_active is active


@pytest.mark.parametrize('changes', [
    {'nama': ' '}, {'nama': 'x' * 121}, {'email': 'bad'},
    {'email': 'x' * 250 + '@test.invalid'}, {'role': 'owner'},
    {'is_active': 'aktif'}, {'password': 'short'}, {'password': 'x' * 129},
])
def test_create_validation(app, changes):
    from app.services.user_service import create_user
    data = dict(nama='Nama Uji', email='valid@test.invalid', password='Secure-test-123', role='penilai', is_active=True)
    data.update(changes)
    with pytest.raises(ValueError):
        create_user(**data)


def test_duplicate_email_and_update(app):
    from app.services.user_service import create_user, update_user
    actor = user('admin', 'actor')
    target = user('penilai', 'target')
    with pytest.raises(ValueError, match='terdaftar'):
        create_user('Duplikat', ' TARGET@Test.Invalid ', 'Secure-test-123', 'admin', True)
    old_hash = target.password_hash
    assert update_user(target, ' Nama Baru ', ' new@test.invalid ', 'pimpinan', False, actor) is target
    db.session.flush()
    assert (target.nama, target.email, target.role, target.is_active) == ('Nama Baru', 'new@test.invalid', 'pimpinan', False)
    assert target.password_hash == old_hash
    with pytest.raises(ValueError, match='terdaftar'):
        update_user(target, 'Nama Baru', actor.email.upper(), 'pimpinan', False, actor)


@pytest.mark.parametrize('role,active', [('penilai', True), ('admin', False)])
def test_self_protection(app, role, active):
    from app.services.user_service import update_user
    actor = user('admin')
    user('admin', 'other-admin')
    with pytest.raises(ValueError, match='dirinya sendiri'):
        update_user(actor, actor.nama, actor.email, role, active, actor)
    assert actor.role == 'admin' and actor.is_active


@pytest.mark.parametrize('role,active', [('penilai', True), ('admin', False)])
def test_last_active_admin(app, role, active):
    from app.services.user_service import update_user
    # Isolated transaction; fixtures can start with existing test-only accounts.
    db.session.execute(update(User).where(User.role == 'admin').values(is_active=False))
    target = user('admin', 'last-admin')
    with pytest.raises(ValueError, match='terakhir'):
        update_user(target, target.nama, target.email, role, active, target)
    assert target.role == 'admin' and target.is_active


def test_admin_can_demote_other_with_remaining_admin(app):
    from app.services.user_service import update_user
    actor = user('admin', 'actor')
    target = user('admin', 'target')
    update_user(target, target.nama, target.email, 'penilai', False, actor)
    db.session.flush()
    assert target.role == 'penilai' and not target.is_active


def test_service_actor_must_be_active_admin(app):
    from app.services.user_service import update_user
    target = user('mahasiswa', 'target')
    for actor in [user('penilai', 'actor'), user('admin', 'inactive', active=False)]:
        with pytest.raises(ValueError):
            update_user(target, target.nama, target.email, 'admin', True, actor)
    assert target.role == 'mahasiswa'


def test_reset_hash_and_password_bounds(app):
    from app.services.user_service import reset_password
    target = user()
    old = target.password_hash
    for password in ['short', 'x' * 129]:
        with pytest.raises(ValueError):
            reset_password(target, password)
        assert target.password_hash == old
    assert reset_password(target, 'Changed-test-123') is target
    db.session.flush()
    assert check_password_hash(target.password_hash, 'Changed-test-123')
    assert not check_password_hash(target.password_hash, 'Password-test-123')


def test_forms_confirmation_and_select_choices(app):
    from app.forms.admin import UserCreateForm, UserEditForm, PasswordResetForm, PeriodForm, UserForm
    from werkzeug.datastructures import MultiDict
    with app.test_request_context('/'):
        data = MultiDict(dict(nama='Nama Uji', email=' USER@Test.Invalid ', password='Secure-test-123', confirmation='mismatch', role='penilai', status='nonaktif'))
        form = UserCreateForm(data, meta={'csrf': False})
        assert not form.validate() and form.confirmation.errors
        data['confirmation'] = data['password']
        form = UserCreateForm(data, meta={'csrf': False})
        assert form.validate(), form.errors
        assert form.email.data == 'user@test.invalid'
        assert UserEditForm(data, meta={'csrf': False}).validate()
        data['password'] = 'short'
        assert not PasswordResetForm(data, meta={'csrf': False}).validate()
        assert PeriodForm and UserForm


def test_user_templates_render(app):
    from flask import render_template
    from app.forms.admin import UserCreateForm, UserEditForm, PasswordResetForm
    from types import SimpleNamespace
    # Template checks do not implement or replace parent-owned production routes.
    if 'admin.user_new' not in app.view_functions:
        app.add_url_rule('/admin/users/new', endpoint='admin.user_new', view_func=lambda: '')
    if 'admin.reset_user_password' not in app.view_functions:
        app.add_url_rule('/admin/users/<int:user_id>/reset-password', endpoint='admin.reset_user_password', view_func=lambda user_id: '')
    target = user('admin')
    with app.test_request_context('/admin/users?q=Nama&role=admin'):
        page = SimpleNamespace(items=[target], has_prev=True, prev_num=1, has_next=True, next_num=3, page=2, pages=3)
        html = render_template('admin/users.html', page=page)
        assert 'Tambah Pengguna' in html and 'q=Nama' in html and 'role=admin' in html
        for form in [UserCreateForm(), UserEditForm(), PasswordResetForm()]:
            html = render_template('admin/user_form.html', form=form, user=target)
            assert 'csrf_token' in html and 'Batal' in html
            if 'password' in form:
                assert 'data-password="password"' in html and 'new-password' in html
            assert target.password_hash not in html


@pytest.mark.parametrize('role', ['penilai', 'pimpinan', 'mahasiswa'])
def test_http_user_management_role_guard(app, role):
    target = user('mahasiswa', 'target')
    c = app.test_client()
    login(c, user(role, 'actor'))
    for path in ['/admin/users/new', f'/admin/users/{target.id_user}/edit', f'/admin/users/{target.id_user}/reset-password']:
        assert c.get(path).status_code == 403
        assert c.post(path, data={'csrf_token': token(c, '/' + role + '/')}).status_code == 403


def test_http_create_edit_reset_and_csrf(app):
    actor = user('admin', 'actor')
    c = app.test_client()
    login(c, actor)
    response = c.get('/admin/users')
    assert response.status_code == 200 and 'Tambah Pengguna' in response.text
    assert '/admin/users/new' in response.text
    path = '/admin/users/new'
    assert c.post(path, data={'nama': 'No CSRF'}).status_code == 400
    data = dict(csrf_token=token(c, path), nama='Akun Baru', email=' HTTP@Test.Invalid ', password='Secure-test-123', confirmation='Secure-test-123', role='penilai', status='nonaktif')
    assert c.post(path, data=data).status_code == 302
    target = db.session.scalar(select(User).where(User.email == 'http@test.invalid'))
    assert target and target.role == 'penilai' and not target.is_active
    assert check_password_hash(target.password_hash, data['password'])
    assert 'sudah terdaftar' in c.post(path, data=data).text
    edit = f'/admin/users/{target.id_user}/edit'
    assert c.post(edit, data={'csrf_token': token(c, edit), 'nama': 'Akun Diubah', 'email': target.email, 'role': 'pimpinan', 'status': 'aktif'}).status_code == 302
    assert target.nama == 'Akun Diubah' and target.role == 'pimpinan' and target.is_active
    reset = f'/admin/users/{target.id_user}/reset-password'
    assert c.post(reset, data={'password': 'Changed-test-123', 'confirmation': 'Changed-test-123'}).status_code == 400
    csrf = token(c, reset)
    assert c.post(reset, data={'csrf_token': csrf, 'password': 'Changed-test-123', 'confirmation': 'mismatch'}).status_code == 200
    assert check_password_hash(target.password_hash, 'Secure-test-123')
    assert c.post(reset, data={'csrf_token': csrf, 'password': 'Changed-test-123', 'confirmation': 'Changed-test-123'}).status_code == 302
    assert check_password_hash(target.password_hash, 'Changed-test-123')


def test_http_self_protection(app):
    actor = user('admin', 'actor')
    c = app.test_client()
    login(c, actor)
    path = f'/admin/users/{actor.id_user}/edit'
    response = c.post(path, data={'csrf_token': token(c, path), 'nama': actor.nama, 'email': actor.email, 'role': 'mahasiswa', 'status': 'nonaktif'})
    assert response.status_code == 200
    assert actor.role == 'admin' and actor.is_active
