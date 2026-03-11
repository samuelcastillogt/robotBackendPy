import os
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://robot:robot@localhost:3306/webflow",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
