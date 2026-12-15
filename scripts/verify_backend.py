"""Non-destructive MariaDB integration checks. All test writes rolled back."""
import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, inspect, text
from flask_migrate import upgrade
from app import create_app
from app.extensions import db


def test_url():
    load_dotenv(Path(__file__).resolve().parents[1] / '.env')
    name = os.environ.get('TEST_DB_NAME')
    if name != 'beaselect_test_db' or name == os.environ.get('DB_NAME'):
        raise RuntimeError('Refusing unsafe test database target')
    return URL.create('mysql+pymysql', username=os.environ['TEST_DB_USER'],
                      password=os.environ.get('TEST_DB_PASSWORD', ''),
                      host=os.environ.get('TEST_DB_HOST', '127.0.0.1'),
                      port=int(os.environ.get('TEST_DB_PORT', '3306')),
                      database=name, query={'charset':'utf8mb4'})


if __name__ == '__main__':
    app = create_app('testing', {'SQLALCHEMY_DATABASE_URI':test_url()})
    with app.app_context():
        with db.engine.connect() as connection:
            assert connection.scalar(text('SELECT DATABASE()')) == 'beaselect_test_db'
        upgrade(directory=str(Path(__file__).resolve().parents[1] / 'migrations'))
        inspector = inspect(db.engine)
        tables = set(inspector.get_table_names()) - {'alembic_version'}
        assert tables == set(db.metadata.tables) and len(tables) == 16
        fks = sum(len(inspector.get_foreign_keys(t)) for t in tables)
        assert fks == 21
        print('MariaDB test migration verified: 16 entities, 21 foreign keys')
