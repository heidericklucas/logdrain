from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LOGDRAIN_")

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/logdrain"
    seed_on_start: bool = False  # demo containers set this to replay the sample corpus on boot
    drain_depth: int = 4
    drain_similarity: float = 0.4
    ewma_alpha: float = 0.3
    ewma_z_threshold: float = 3.0
    ewma_warmup: int = 5
