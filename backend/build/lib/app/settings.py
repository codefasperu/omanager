from functools import lru_cache

from pydantic import EmailStr, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    database_url: str | None = None
    database_host: str = "postgres"
    database_port: int = 5432
    database_name: str = Field(validation_alias="POSTGRES_DB")
    database_user: str = Field(validation_alias="POSTGRES_USER")
    database_password: SecretStr = Field(validation_alias="POSTGRES_PASSWORD")
    jwt_secret: SecretStr = Field(validation_alias="JWT_SECRET")
    bootstrap_admin_email: EmailStr = Field(validation_alias="BOOTSTRAP_ADMIN_EMAIL")
    bootstrap_admin_password: SecretStr = Field(validation_alias="BOOTSTRAP_ADMIN_PASSWORD")
    public_origin: str = "https://omanager.codefasperu.com"
    cookie_secure: bool = True
    access_token_ttl_minutes: int = Field(default=30, ge=5, le=120)

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret.encode()) < 32 or secret.startswith("replace-with-"):
            raise ValueError("JWT_SECRET must be a unique value of at least 32 bytes")
        return value

    @field_validator("bootstrap_admin_password")
    @classmethod
    def validate_bootstrap_password(cls, value: SecretStr) -> SecretStr:
        password = value.get_secret_value()
        if len(password) < 14 or password.startswith("replace-with-"):
            raise ValueError("BOOTSTRAP_ADMIN_PASSWORD must be a unique password of at least 14 characters")
        return value

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        return URL.create(
            "postgresql+psycopg",
            username=self.database_user,
            password=self.database_password.get_secret_value(),
            host=self.database_host,
            port=self.database_port,
            database=self.database_name,
        ).render_as_string(hide_password=False)

    @property
    def normalized_public_origin(self) -> str:
        return self.public_origin.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
