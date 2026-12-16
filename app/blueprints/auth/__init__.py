from flask import Blueprint, render_template, redirect, url_for, flash, request, session

bp = Blueprint('auth', __name__, url_prefix='/auth')

from flask_login import login_user, logout_user, current_user, login_required
from app.forms.auth import LoginForm, RegisterForm, LogoutForm
from app.services.auth_service import register_student, authenticate
from time import monotonic
from threading import Lock

_attempts = {}
_attempt_lock = Lock()


def dashboard():
    from urllib.parse import urlsplit
    target = request.args.get('next', '')
    try:
        parsed = urlsplit(target)
    except ValueError:
        return redirect(url_for(f'{current_user.role}.index'))
    if (target.startswith('/ml/prediksi') and not target.startswith('//')
            and not parsed.netloc and not parsed.scheme and '\\' not in target
            and current_user.role == 'user'):
        return redirect(target)
    return redirect(url_for(f'{current_user.role}.index'))


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return dashboard()
    form = LoginForm()
    if form.validate_on_submit():
        key = request.remote_addr or 'local'
        now = monotonic()
        with _attempt_lock:
            # Bounded, process-local throttling for the local development server.
            for address in list(_attempts):
                _attempts[address] = [t for t in _attempts[address] if now - t < 300]
                if not _attempts[address]:
                    del _attempts[address]
            blocked = len(_attempts.get(key, [])) >= 5
            if len(_attempts) >= 10000 and key not in _attempts:
                blocked = True
            if not blocked:
                _attempts.setdefault(key, []).append(now)
        if blocked:
            flash('Terlalu banyak percobaan. Tunggu lima menit.')
            return render_template('auth/form.html', form=form, title='Masuk', register=False), 429
        user = authenticate(form.email.data, form.password.data)
        if user:
            with _attempt_lock:
                _attempts.pop(key, None)
            session.clear()
            login_user(user, remember=False)
            session.permanent = True
            return dashboard()
        flash('Email atau kata sandi salah, atau akun tidak aktif.')
    return render_template('auth/form.html', form=form, title='Masuk', register=False)


@bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return dashboard()
    form = RegisterForm()
    if form.validate_on_submit():
        if 'role' in request.form and request.form['role'] != 'user':
            from flask import abort
            abort(400)
        try:
            register_student(form.nama.data, form.email.data, form.password.data)
        except ValueError as error:
            form.email.errors.append(str(error))
        else:
            flash('Pendaftaran berhasil. Silakan masuk.')
            return redirect(url_for('auth.login'))
    return render_template('auth/form.html', form=form, title='Daftar mahasiswa', register=True)


@bp.post('/logout')
@login_required
def logout():
    form = LogoutForm()
    if not form.validate_on_submit():
        from flask import abort
        abort(400)
    logout_user()
    session.clear()
    return redirect(url_for('auth.login'))

