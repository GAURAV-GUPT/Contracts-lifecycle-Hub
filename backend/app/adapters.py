"""Pluggable infrastructure adapters: document storage, e-signature, notifications.

Local implementations are used for development and tests; GCP / vendor
implementations are selected by settings in production.
"""
import logging
import uuid
from pathlib import Path
from typing import Protocol

from .config import Settings

log = logging.getLogger("clm")


# --- Document storage ------------------------------------------------------
class Storage(Protocol):
    def save(self, key: str, data: bytes, content_type: str) -> None: ...
    def read(self, key: str) -> bytes: ...


class LocalStorage:
    def __init__(self, base_path: str):
        self.base = Path(base_path)

    def _path(self, key: str) -> Path:
        path = (self.base / key).resolve()
        if not str(path).startswith(str(self.base.resolve())):
            raise ValueError("invalid storage key")
        return path

    def save(self, key: str, data: bytes, content_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()


class GCSStorage:
    """Google Cloud Storage. On Cloud Run, credentials come from the service account (ADC)."""

    def __init__(self, bucket_name: str):
        from google.cloud import storage  # imported lazily so tests don't need the SDK

        self.bucket = storage.Client().bucket(bucket_name)

    def save(self, key: str, data: bytes, content_type: str) -> None:
        self.bucket.blob(key).upload_from_string(data, content_type=content_type)

    def read(self, key: str) -> bytes:
        return self.bucket.blob(key).download_as_bytes()


class DatabaseStorage:
    """Stores documents in the stored_files table. Suits serverless hosts with no persistent disk.

    Keep uploads modest (Vercel caps request bodies at 4.5 MB); use GCS for large volumes.
    """

    def __init__(self, session_factory):
        self.session_factory = session_factory

    def save(self, key: str, data: bytes, content_type: str) -> None:
        from .models import StoredFile

        with self.session_factory() as session:
            session.merge(StoredFile(key=key, content_type=content_type, data=data))
            session.commit()

    def read(self, key: str) -> bytes:
        from .models import StoredFile

        with self.session_factory() as session:
            row = session.get(StoredFile, key)
            if row is None:
                raise FileNotFoundError(key)
            return row.data


def make_storage(settings: Settings, session_factory=None) -> Storage:
    backend = settings.storage_backend
    if backend == "local" and settings.serverless:
        backend = "db"  # a serverless function's disk is temporary
    if backend == "db":
        if session_factory is None:
            raise RuntimeError("The db storage backend needs a database session factory")
        return DatabaseStorage(session_factory)
    if backend == "gcs":
        if not settings.gcs_bucket:
            raise RuntimeError("CLM_GCS_BUCKET must be set when CLM_STORAGE_BACKEND=gcs")
        return GCSStorage(settings.gcs_bucket)
    return LocalStorage(settings.local_storage_path)


# --- E-signature -----------------------------------------------------------
class ESignProvider(Protocol):
    def send(self, *, contract_id: int, title: str, document: bytes, filename: str,
             signer_emails: list[str]) -> str:
        """Create an envelope and return its id. Status arrives later via webhook."""
        ...


class StubESignProvider:
    """Records envelopes in memory. Simulate signing by POSTing to /api/webhooks/esign."""

    def __init__(self):
        self.sent: list[dict] = []

    def send(self, *, contract_id, title, document, filename, signer_emails) -> str:
        envelope_id = f"stub-{uuid.uuid4()}"
        self.sent.append({"envelope_id": envelope_id, "contract_id": contract_id, "signers": signer_emails})
        log.info("E-sign stub: envelope %s for contract %s", envelope_id, contract_id)
        return envelope_id


def make_esign(settings: Settings) -> ESignProvider:
    if settings.esign_provider == "stub":
        return StubESignProvider()
    # Add DocuSignProvider / AdobeSignProvider implementing ESignProvider here.
    raise NotImplementedError(f"E-sign provider '{settings.esign_provider}' not implemented")


# --- Notifications -----------------------------------------------------------
class Notifier:
    """Logs notifications. Swap for SendGrid / Gmail API / Google Chat webhook / Pub/Sub."""

    def notify(self, to: list[str], subject: str, body: str) -> None:
        log.info("NOTIFY %s | %s | %s", ", ".join(to), subject, body)
