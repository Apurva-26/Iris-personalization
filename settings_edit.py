from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    data_dir: Path = Path("data")
    db_path: Path = Path("data/iris.db")
    raw_exports_dir: Path = Path("data/raw_exports")
    partners_csv: Path = Path("data/partners.csv")
    conversation_gap_minutes: int = 45
    burst_merge_minutes: int = 2
    embed_context_turns: int = 2
    prompt_context_turns: int = 6
    local_timezone: str = "America/New_York"


settings = Settings()
