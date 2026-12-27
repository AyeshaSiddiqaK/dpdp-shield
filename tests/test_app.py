import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.consent.database import Base, get_db


@pytest.fixture
def client(tmp_path):
    test_database = tmp_path / "test.db"

    test_engine = create_engine(
        f"sqlite:///{test_database}",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine
    )

    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture
def admin_headers():
    return {
        "X-Admin-Key": os.getenv("ADMIN_API_KEY", "")
    }


def test_home(client):
    assert client.get("/").status_code == 200


def test_health(client):
    assert client.get("/health").status_code == 200


def test_admin_rejects_missing_key(client):
    assert client.get("/audit/pytest-user").status_code in (401, 403)


def test_admin_rejects_invalid_key(client):
    response = client.get(
        "/audit/pytest-user",
        headers={"X-Admin-Key": "invalid-test-key"}
    )
    assert response.status_code in (401, 403)


def test_consent_workflow(client, admin_headers):
    response = client.post(
        "/consent/grant",
        headers=admin_headers,
        json={
            "user_id": "pytest-consent-user",
            "purpose": "testing",
            "notice_version": "1.0"
        }
    )
    assert response.status_code == 200


def test_chat_without_consent(client):
    response = client.post(
        "/chat",
        json={
            "user_id": "pytest-no-consent",
            "purpose": "testing",
            "message": "Hello"
        }
    )
    assert response.status_code in (400, 403)


def test_chat_with_consent(client, admin_headers):
    client.post(
        "/consent/grant",
        headers=admin_headers,
        json={
            "user_id": "pytest-chat-user",
            "purpose": "testing",
            "notice_version": "1.0"
        }
    )

    response = client.post(
        "/chat",
        json={
            "user_id": "pytest-chat-user",
            "purpose": "testing",
            "message": "My phone number is 9876543210"
        }
    )

    assert response.status_code == 200


def test_erasure_requires_admin_key(client):
    assert client.delete("/erase/pytest-user").status_code in (401, 403)


def test_consent_withdrawal(client, admin_headers):
    user_id = "pytest-withdraw-user"

    client.post(
        "/consent/grant",
        headers=admin_headers,
        json={
            "user_id": user_id,
            "purpose": "testing",
            "notice_version": "1.0"
        }
    )

    withdraw = client.post(
        "/consent/withdraw",
        headers=admin_headers,
        json={
            "user_id": user_id,
            "purpose": "testing"
        }
    )
    assert withdraw.status_code == 200

    check = client.get(
        f"/consent/check/{user_id}",
        headers=admin_headers,
        params={"purpose": "testing"}
    )

    assert check.status_code == 200
    assert check.json()["consent_active"] is False


def test_erasure_deletes_user_records(client, admin_headers):
    user_id = "pytest-erase-user"

    client.post(
        "/consent/grant",
        headers=admin_headers,
        json={
            "user_id": user_id,
            "purpose": "testing",
            "notice_version": "1.0"
        }
    )

    response = client.delete(
        f"/erase/{user_id}",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["consent_records_deleted"] >= 1