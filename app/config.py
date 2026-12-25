"""Settings, read from environment variables or a local .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # A key pasted into Render's form may bring a space or a line break along.
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", extra="ignore", str_strip_whitespace=True
    )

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

    # Genie's models, tried from left to right: the quick one with 500 free calls a day, two quick
    # ones with 100 each, and a slower one with 500. One without a key is skipped, and with no keys
    # at all Genie works with plain rules only.
    genie_models: str = (
        "gemini:gemini-3.5-flash-lite,groq:openai/gpt-oss-120b,groq:openai/gpt-oss-20b,"
        "gemini:gemini-3.1-flash-lite"
    )
    gemini_api_key: str = ""
    groq_api_key: str = ""
    # Any other server with OpenAI's chat format: "other:model-name" in genie_models.
    other_base_url: str = ""
    other_api_key: str = ""

    # Where people open this app. The weather service wants to know who asks, so without an address
    # there is no weather, as in the tests and the evals. Render names the address by itself.
    app_url: str = Field("", validation_alias=AliasChoices("APP_URL", "RENDER_EXTERNAL_URL"))

    # From one address. The evals need more.
    chat_messages_per_minute: int = 60

    # Web and MCP tokens last past the 31 January review window.
    token_ttl_days: int = 60
    eval_token_ttl_days: int = 7


@lru_cache
def get_settings() -> Settings:
    return Settings()
