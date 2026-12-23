"""Settings, read from environment variables or a local .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    # Empty means a local SQLite file, so the project runs with no setup.
    # In production this is the Neon Postgres connection string.
    database_url: str = ""
    data_dir: Path = ROOT / "data"
    render: bool = False  # Render sets this to true on its servers

    # How long a confirmation id from preview_order stays valid.
    confirmation_ttl_seconds: int = 600
    # Orders above this total (in rupees) need a second yes.
    high_value_rupees: int = 2000
    # The order simulator runs this many times faster than real time. At 5, even the quickest
    # dish leaves two real minutes to cancel, and a delivery takes 5 to 12 minutes to watch.
    order_sim_speed: float = 5

    # Web and MCP tokens last past the 31 January review window.
    token_ttl_days: int = 60
    eval_token_ttl_days: int = 7


@lru_cache
def get_settings() -> Settings:
    return Settings()
