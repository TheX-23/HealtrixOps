"""Pytest fixtures with an isolated SQLite database for testing."""

import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Disable auto-seeding and external service calls during unit tests so test assertions are deterministic
os.environ["AUTO_SEED_DEMO_DATA"] = "false"
os.environ["USE_MOCK_AI"] = "true"
os.environ["USE_MOCK_EXECUTION"] = "true"
os.environ["RECOVERY_MODE"] = "mock"
os.environ["MONITORING_ENABLED"] = "false"
os.environ["AUTH_ENABLED"] = "true"
os.environ["ADMIN_API_TOKEN"] = "test-admin-token"
os.environ["OPERATOR_API_TOKEN"] = "test-operator-token"
os.environ["MONITORING_API_TOKEN"] = "test-monitoring-token"
os.environ["EXECUTOR_API_TOKEN"] = "test-executor-token"

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.monitoring_service import monitoring_service  # noqa: E402


@pytest.fixture()
def test_db(tmp_path):
    monitoring_service.reset_runtime_state()
    db_file = tmp_path / "test_healtrixops.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestingSessionLocal
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def client(test_db):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def admin_headers():
    return {"Authorization": "Bearer test-admin-token"}


@pytest.fixture()
def operator_headers():
    return {"Authorization": "Bearer test-operator-token"}


@pytest.fixture()
def monitoring_headers():
    return {"Authorization": "Bearer test-monitoring-token"}


@pytest.fixture()
def executor_headers():
    return {"Authorization": "Bearer test-executor-token"}
