from decimal import Decimal

from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All settings come from env vars prefixed CLM_ (e.g. CLM_DATABASE_URL).

    On Cloud Run, secrets (DB password, JWT secret, webhook secret, job token)
    are injected from Secret Manager as env vars.
    """

    model_config = SettingsConfigDict(env_prefix="CLM_", env_file=".env", extra="ignore")

    env: Literal["dev", "prod"] = "dev"

    # Cloud SQL via unix socket on Cloud Run:
    #   postgresql+psycopg://USER:PASS@/clm?host=/cloudsql/PROJECT:REGION:INSTANCE
    database_url: str = "postgresql+psycopg://clm:clm@localhost:5432/clm"
    create_tables_on_startup: bool = True

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 480

    storage_backend: str = "local"  # "local" | "gcs"
    local_storage_path: str = "./data/uploads"
    gcs_bucket: str | None = None
    max_upload_mb: int = 25

    esign_provider: str = "stub"  # "stub" | "docusign" (to implement)
    esign_webhook_secret: str = "change-me-webhook"
    job_token: str = "change-me-job"

    cors_origins: list[str] = ["http://localhost:5173"]

    finance_approval_threshold: Decimal = Decimal("50000")
    executive_approval_threshold: Decimal = Decimal("250000")

    @model_validator(mode="after")
    def _require_strong_secrets_in_prod(self):
        if self.env == "prod":
            for name in ("jwt_secret", "esign_webhook_secret", "job_token"):
                value = getattr(self, name)
                if value.startswith("change-me") or len(value) < 32:
                    raise ValueError(f"{name} must be set to a random value of at least 32 characters in prod")
        return self
