import os
import secrets
from datetime import timedelta
from sqlalchemy import URL


def settings(environment):
    if environment not in {'development', 'testing'}:
        raise ValueError('Lingkungan harus development atau testing')
    testing = environment == 'testing'
    local_sqlite = os.getenv('BEASELECT_DB') == 'sqlite'
    secret = os.getenv('SECRET_KEY') or secrets.token_hex(32)
    database_url = None
    if not (testing or local_sqlite):
        database_url = URL.create(
            'mysql+pymysql', username=os.getenv('DB_USER', 'beaselect_app'),
            password=os.getenv('DB_PASSWORD', ''), host=os.getenv('DB_HOST', '127.0.0.1'),
            port=int(os.getenv('DB_PORT', '3306')), database=os.getenv('DB_NAME', 'beaselect_db'),
            query={'charset': 'utf8mb4'},
        )
    return dict(
        TESTING=testing, DEBUG=False, SECRET_KEY=secret,
        APP_ENV=environment,
        SQLALCHEMY_DATABASE_URI=(
            'sqlite:///:memory:' if testing else 'sqlite:///beaselect.db' if local_sqlite else database_url
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={} if testing or local_sqlite else {
            'pool_pre_ping': True, 'pool_recycle': 1800,
            'connect_args': {'connect_timeout': 3},
        },
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=False,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        MAX_CONTENT_LENGTH=8 * 1024 * 1024,
        WTF_CSRF_ENABLED=True,
    )
