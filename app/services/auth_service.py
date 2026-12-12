from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models import User


def register_student(nama, email, password):
    email = email.strip().lower()
    if db.session.scalar(select(User).where(User.email == email)):
        raise ValueError('Email sudah terdaftar.')
    user = User(nama=nama.strip(), email=email,
                password_hash=generate_password_hash(password), role='mahasiswa', is_active=True)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ValueError('Email sudah terdaftar.') from None
    return user


def authenticate(email, password):
    user = db.session.scalar(select(User).where(User.email == email.strip().lower()))
    # Uniform password work when account is absent; no plaintext credentials stored.
    candidate = user.password_hash if user else generate_password_hash('unusable-absent-user')
    valid = check_password_hash(candidate, password)
    return user if user and user.is_active and valid else None
