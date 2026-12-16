import logging
from pathlib import Path
from flask import Flask, render_template
from dotenv import load_dotenv
from werkzeug.exceptions import HTTPException
from app.config import settings
from app.extensions import db, migrate, login_manager, csrf


def create_app(environment=None, test_config=None):
    import os
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / '.env', override=False)
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(settings(environment or os.getenv('APP_ENV', 'development')))
    if test_config:
        app.config.update(test_config)
    from app import models
    from app.presentation.formatters import register
    register(app)
    db.init_app(app)
    migrate.init_app(app, db, directory=str(root / 'migrations'))
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Silakan masuk untuk melanjutkan.'
    csrf.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        from app.models import User
        if not str(user_id).isdigit():
            return None
        user = db.session.get(User, int(user_id))
        return user if user and user.is_active else None

    from app.blueprints import register_blueprints
    register_blueprints(app)
    if not app.logger.handlers:
        app.logger.addHandler(logging.StreamHandler())
    app.logger.setLevel(logging.INFO)

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {400: 'Permintaan tidak valid atau token keamanan kedaluwarsa.',
                    403: 'Anda tidak memiliki akses.', 404: 'Halaman tidak ditemukan.',
                    405: 'Metode permintaan tidak diizinkan.',
                    413: 'Ukuran berkas melebihi batas.',
                    503: 'Modul belum tersedia pada tahap fondasi.'}
        response = error.get_response()
        response.data = render_template('errors/error.html', code=error.code,
                                       message=messages.get(error.code, 'Permintaan tidak dapat diproses.'))
        response.content_type = 'text/html; charset=utf-8'
        return response

    @app.errorhandler(500)
    def server_error(error):
        return render_template('errors/error.html', code=500,
                               message='Terjadi kendala pada server. Silakan coba kembali.'), 500

    @app.before_request
    def development_local_only():
        from flask import request, abort
        if not app.testing and app.config['APP_ENV'] == 'development' and request.remote_addr not in {'127.0.0.1', '::1'}:
            abort(403)

    @app.after_request
    def secure_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; style-src 'self'; script-src 'self'; "
            "img-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'")
        return response

    @app.cli.command('check-db')
    def check_db():
        import click
        from sqlalchemy import text
        from sqlalchemy.exc import SQLAlchemyError
        try:
            with db.engine.connect() as connection:
                connection.execute(text('SELECT 1'))
            click.echo('Koneksi SQL berhasil; tidak ada perubahan skema/data.')
        except SQLAlchemyError:
            raise click.ClickException('Koneksi SQL gagal. Periksa XAMPP, database dan kredensial lokal.') from None

    @app.context_processor
    def shared_forms():
        from app.forms.auth import LogoutForm
        from app.services.navigation_service import navigation
        return {'logout_form': LogoutForm(),'navigation_items':navigation()}

    @app.context_processor
    def dashboard_presentation():
        from flask import request
        from flask_login import current_user
        if current_user.is_authenticated and request.endpoint in {'admin.index','user.index','mahasiswa.index'}:
            from app.services.presentation_service import dashboard_context
            return dashboard_context()
        return {}

    from app.cli import register_cli
    register_cli(app)
    return app
