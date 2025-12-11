from __future__ import annotations

from pydantic import AnyHttpUrl, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_path: str = Field(
        default="/data/metadevdroid.sqlite", validation_alias="METADROID_DATABASE_PATH"
    )

    jwt_secret_key: str = Field(default="dev-secret-change-me", validation_alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", validation_alias="JWT_ALGORITHM")
    jwt_access_token_expire_minutes: int = Field(
        default=60, validation_alias="JWT_ACCESS_TOKEN_EXPIRE_MINUTES"
    )

    admin_username: str = Field(default="admin", validation_alias="ADMIN_USERNAME")
    admin_password: str = Field(default="admin", validation_alias="ADMIN_PASSWORD")

    redis_url: str = Field(default="redis://localhost:6379/0", validation_alias="REDIS_URL")
    chroma_url: AnyHttpUrl = Field(default="http://localhost:8000", validation_alias="CHROMA_URL")
    ollama_url: AnyHttpUrl = Field(default="http://localhost:11434", validation_alias="OLLAMA_URL")
