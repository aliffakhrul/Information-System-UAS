from app.config import settings


def test_local_sqlite_ignores_unrelated_mysql_port(monkeypatch):
    monkeypatch.setenv("BEASELECT_DB", "sqlite")
    monkeypatch.setenv("DB_PORT", "not-a-port")
    assert settings("development")["SQLALCHEMY_DATABASE_URI"] == "sqlite:///beaselect.db"


def test_testing_ignores_unrelated_mysql_port(monkeypatch):
    monkeypatch.setenv("DB_PORT", "")
    assert settings("testing")["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"


def test_mysql_configuration_still_uses_port(monkeypatch):
    monkeypatch.delenv("BEASELECT_DB", raising=False)
    monkeypatch.setenv("DB_PORT", "3307")
    url = settings("development")["SQLALCHEMY_DATABASE_URI"]
    assert url.drivername == "mysql+pymysql"
    assert url.port == 3307
