from functools import lru_cache

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Internal File Storage API"
    api_prefix: str = "/api"
    app_base_url: str = Field(alias="APP_BASE_URL")

    postgres_db: str = Field(default="file_storage", alias="POSTGRES_DB")
    postgres_user: str = Field(default="file_storage", alias="POSTGRES_USER")
    postgres_password: str = Field(default="change_me", alias="POSTGRES_PASSWORD")
    postgres_host: str = Field(default="postgres", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    database_url_override: str | None = Field(default=None, alias="DATABASE_URL")

    minio_endpoint: str = Field(default="minio:9000", alias="MINIO_ENDPOINT")
    minio_access_key: str = Field(default="minioadmin", alias="MINIO_ACCESS_KEY")
    minio_secret_key: str = Field(default="change_me_minio", alias="MINIO_SECRET_KEY")
    minio_bucket: str = Field(default="files", alias="MINIO_BUCKET")
    minio_secure: bool = Field(default=False, alias="MINIO_SECURE")
    minio_region: str = Field(default="us-east-1", alias="MINIO_REGION")
    minio_presigned_url_expires_seconds: int = Field(
        default=3600,
        alias="MINIO_PRESIGNED_URL_EXPIRES_SECONDS",
    )
    file_view_token_expire_seconds: int = Field(
        default=3600,
        alias="FILE_VIEW_TOKEN_EXPIRE_SECONDS",
    )

    jwt_secret_key: str = Field(min_length=32, alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_access_token_expire_minutes: int = Field(
        default=60,
        alias="JWT_ACCESS_TOKEN_EXPIRE_MINUTES",
    )

    admin_email: str | None = Field(default=None, alias="ADMIN_EMAIL")
    admin_username: str | None = Field(default=None, alias="ADMIN_USERNAME")
    admin_password: str | None = Field(default=None, alias="ADMIN_PASSWORD")

    backend_cors_origins: str = Field(alias="BACKEND_CORS_ORIGINS")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @computed_field
    @property
    def database_url(self) -> str:
        if self.database_url_override:
            return self.database_url_override

        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.backend_cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def minio_endpoint_url(self) -> str:
        if self.minio_endpoint.startswith(("http://", "https://")):
            return self.minio_endpoint

        scheme = "https" if self.minio_secure else "http"
        return f"{scheme}://{self.minio_endpoint}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
