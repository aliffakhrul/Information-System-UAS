"""Validated user mutations. Routes enforce admin access and own commit/rollback."""
import re
from sqlalchemy import func, select
from werkzeug.security import generate_password_hash
from app.extensions import db
from app.models import User

ROLES = ('admin', 'penilai', 'pimpinan', 'mahasiswa')


def _identity(nama, email, role, is_active, user=None):
    nama = nama.strip() if isinstance(nama, str) else ''
    email = email.strip().lower() if isinstance(email, str) else ''
    if not 2 <= len(nama) <= 120:
        raise ValueError('Nama harus 2–120 karakter.')
    if len(email) > 255 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        raise ValueError('Alamat email tidak valid.')
    if role not in ROLES:
        raise ValueError('Role akun tidak valid.')
    if not isinstance(is_active, bool):
        raise ValueError('Status akun tidak valid.')
    query = select(User.id_user).where(func.lower(func.trim(User.email)) == email)
    if user is not None:
        query = query.where(User.id_user != user.id_user)
    with db.session.no_autoflush:
        if db.session.scalar(query) is not None:
            raise ValueError('Email sudah terdaftar.')
    return nama, email


def _password_hash(password):
    if not isinstance(password, str) or not 10 <= len(password) <= 128:
        raise ValueError('Kata sandi harus 10–128 karakter.')
    return generate_password_hash(password)


def create_user(nama, email, password, role, is_active):
    nama, email = _identity(nama, email, role, is_active)
    user = User(nama=nama, email=email, password_hash=_password_hash(password),
                role=role, is_active=is_active)
    db.session.add(user)
    return user


def update_user(user, nama, email, role, is_active, actor):
    # Serialize every update on the same ordered active-admin set. Locking only
    # the target permits two administrators to demote one another concurrently.
    with db.session.no_autoflush:
        admins = db.session.scalars(
            select(User).where(User.role == 'admin', User.is_active.is_(True))
            .order_by(User.id_user).with_for_update()
            .execution_options(populate_existing=True)
        ).all()
        if actor is None or actor.id_user not in {admin.id_user for admin in admins}:
            raise ValueError('Hanya administrator aktif yang dapat mengubah akun.')
        target = db.session.scalar(
            select(User).where(User.id_user == user.id_user).with_for_update()
            .execution_options(populate_existing=True)
        )
        if target is None:
            raise ValueError('Akun tidak ditemukan.')
        nama, email = _identity(nama, email, role, is_active, target)
        removes_admin = target.role == 'admin' and target.is_active and (role != 'admin' or not is_active)
        if removes_admin and len(admins) <= 1:
            raise ValueError('Administrator aktif terakhir tidak dapat dinonaktifkan atau diturunkan hak aksesnya.')
        if actor.id_user == target.id_user and (role != 'admin' or not is_active):
            raise ValueError('Administrator tidak dapat menonaktifkan atau menurunkan hak akses dirinya sendiri.')
        target.nama, target.email = nama, email
        target.role, target.is_active = role, is_active
    return target


def reset_password(user, password):
    user.password_hash = _password_hash(password)
    return user
