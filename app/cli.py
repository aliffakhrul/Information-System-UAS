import click
from sqlalchemy import func, select
from werkzeug.security import generate_password_hash
from app.extensions import db


def register_cli(app):
    @app.cli.command('create-admin')
    @click.option('--email', prompt='Email administrator')
    @click.option('--nama', prompt='Nama administrator')
    @click.password_option(confirmation_prompt=True)
    def create_admin(email, nama, password):
        from app.models import User
        import re
        email = email.strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email) or not 10 <= len(password) <= 128 or not 2 <= len(nama.strip()) <= 120:
            raise click.ClickException('Email, nama atau panjang kata sandi tidak valid.')
        existing_email = db.session.scalar(
            select(User.id_user).where(func.lower(func.trim(User.email)) == email)
        )
        if existing_email:
            raise click.ClickException('Email sudah digunakan; akun tidak diubah.')
        db.session.add(User(email=email, nama=nama.strip(), role='admin', is_active=True,
                            password_hash=generate_password_hash(password)))
        db.session.commit()
        click.echo('Administrator dibuat. Kata sandi tidak ditampilkan.')

    @app.cli.command('seed-config')
    @click.option('--periode-id', type=int, required=True)
    def seed_config(periode_id):
        from app.models import PeriodeSeleksi
        from app.services.configuration_service import create_initial_configuration
        period = db.session.get(PeriodeSeleksi, periode_id)
        if not period:
            raise click.ClickException('Periode tidak ditemukan.')
        create_initial_configuration(period)
        db.session.commit()
        click.echo('Konfigurasi C1–C5 tersedia dalam status rancangan; tidak ada responden dibuat.')
