import pytest
from pydantic import ValidationError

from app.config import Settings

STRONG = "x" * 32


def test_dev_allows_default_secrets():
    assert Settings(env="dev").jwt_secret == "change-me"


def test_prod_rejects_default_or_short_secrets():
    with pytest.raises(ValidationError, match="jwt_secret"):
        Settings(env="prod", jwt_secret="short", esign_webhook_secret=STRONG, job_token=STRONG)
    with pytest.raises(ValidationError, match="job_token"):
        Settings(env="prod", jwt_secret=STRONG, esign_webhook_secret=STRONG)


def test_prod_accepts_strong_secrets():
    s = Settings(env="prod", jwt_secret=STRONG, esign_webhook_secret=STRONG, job_token=STRONG,
                 create_tables_on_startup=False)
    assert s.env == "prod"
