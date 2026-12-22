import pytest

from app.config import get_settings
from app.db import make_engine, postgres_options

NEON = "neondb?sslmode=require&channel_binding=require"


def test_neon_url_is_made_usable():
    """Neon's console gives libpq options that our async driver rejects."""
    url, connect_args = postgres_options(f"postgresql://me:p%40ss@ep-cool.neon.tech/{NEON}")
    assert url.drivername == "postgresql+asyncpg"
    assert url.password == "p@ss"
    assert dict(url.query) == {}
    assert connect_args == {"ssl": "require"}


def test_pooled_neon_url_does_not_reuse_prepared_statements():
    """Pooled connections are shared between clients, so named statements would collide."""
    url, connect_args = postgres_options(f"postgres://me:x@ep-cool-pooler.neon.tech/{NEON}")
    assert url.query["prepared_statement_cache_size"] == "0"
    assert connect_args["statement_cache_size"] == 0
    make_name = connect_args["prepared_statement_name_func"]
    assert make_name() != make_name()


def test_the_hosted_app_refuses_to_run_on_a_disk_that_gets_wiped(monkeypatch):
    monkeypatch.setattr(get_settings(), "render", True)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        make_engine("")
