from sqlalchemy.engine import make_url
import pytest
from coach.storage import configured_database_url


@pytest.fixture(autouse=True)
def clear_database_environment(monkeypatch):
    for key in ('DATABASE_URL','POSTGRES_HOST','POSTGRES_PASSWORD','POSTGRES_PORT','POSTGRES_USER','POSTGRES_DB'):
        monkeypatch.delenv(key,raising=False)


def test_default_keeps_local_sqlite():
    assert configured_database_url() is None


def test_explicit_database_url_keeps_existing_deployments(monkeypatch):
    monkeypatch.setenv('DATABASE_URL','sqlite:///explicit.db')
    monkeypatch.setenv('POSTGRES_HOST','db')
    assert configured_database_url()=='sqlite:///explicit.db'


def test_postgres_password_round_trips_without_url_syntax_interpretation(monkeypatch):
    password='sample:@/#%+? space'
    monkeypatch.setenv('POSTGRES_HOST','db')
    monkeypatch.setenv('POSTGRES_PASSWORD',password)
    url=make_url(configured_database_url())
    assert url.password==password and url.host=='db' and url.port==5432
    assert url.username=='coach' and url.database=='coach'


def test_postgres_requires_password(monkeypatch):
    monkeypatch.setenv('POSTGRES_HOST','db')
    with pytest.raises(ValueError,match='POSTGRES_PASSWORD'):
        configured_database_url()
