"""Pytest fixtures providing isolated test database and FastAPI TestClient."""

from collections.abc import Generator
import os
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Configure test environment before importing app modules
os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = "test-suite-secret-key-minimum-32-characters-long"
os.environ["DATABASE_URL"] = "sqlite:///./var/test_suite.db"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["COOKIE_SECURE"] = "false"

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.db.seed import seed_rbac  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    settings = get_settings()
    settings.HOSTING_ROOT = str(tmp_path / "hosting")
    settings.BACKUP_ROOT = str(tmp_path / "backups")
    settings.KEYS_ROOT = str(tmp_path / "keys")
    settings.LICENSE_PRIVATE_KEY_PATH = str(tmp_path / "keys" / "license_ed25519.pem")
    settings.LICENSE_PUBLIC_KEY_PATH = str(tmp_path / "keys" / "license_ed25519.pub")
    settings.STRIPE_WEBHOOK_SECRET = "whsec_test_secret_for_signature_checks"
    settings.ensure_local_dirs()

    db_file = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as db:
        seed_rbac(db)
        yield db

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    rate_limiter.reset()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
