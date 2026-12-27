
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


# --------------------------------------------------
# TEST DATABASE FIXTURE
# --------------------------------------------------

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


# --------------------------------------------------
# AUTHENTICATION HELPERS
# --------------------------------------------------

@pytest.fixture
def admin_headers():
    return {
        "X-Admin-Key": os.getenv("ADMIN_API_KEY", "")
    }


def register_test_user(client, admin_headers, user_id):
    response = client.post(
        "/users/register",
        headers=admin_headers,
        json={"user_id": user_id}
    )

    assert response.status_code == 200
    return response.json()["api_key"]


def grant_test_consent(client, api_key):
    return client.post(
        "/consent/grant",
        headers={"X-User-Key": api_key},
        json={
            "purpose": "testing",
            "notice_version": "1.0"
        }
    )


# --------------------------------------------------
# BASIC ENDPOINT TESTS
# --------------------------------------------------

def test_home(client):
    response = client.get("/")
    assert response.status_code == 200


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200


# --------------------------------------------------
# ADMIN AUTHENTICATION TESTS
# --------------------------------------------------

def test_admin_rejects_missing_key(client):
    response = client.get("/audit/pytest-user")
    assert response.status_code in (401, 403)


def test_admin_rejects_invalid_key(client):
    response = client.get(
        "/audit/pytest-user",
        headers={"X-Admin-Key": "invalid-test-key"}
    )

    assert response.status_code in (401, 403)


# --------------------------------------------------
# USER REGISTRATION TESTS
# --------------------------------------------------

def test_user_registration_requires_admin(client):
    response = client.post(
        "/users/register",
        json={"user_id": "unauthorized-user"}
    )

    assert response.status_code in (401, 403)


def test_user_registration(client, admin_headers):
    response = client.post(
        "/users/register",
        headers=admin_headers,
        json={"user_id": "pytest-user"}
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["api_key"]


def test_duplicate_user_registration(client, admin_headers):
    register_test_user(
        client, admin_headers, "duplicate-user"
    )

    response = client.post(
        "/users/register",
        headers=admin_headers,
        json={"user_id": "duplicate-user"}
    )

    assert response.status_code == 409


# --------------------------------------------------
# CHAT AUTHENTICATION TESTS
# --------------------------------------------------

def test_chat_requires_user_key(client):
    response = client.post(
        "/chat",
        json={
            "purpose": "testing",
            "message": "Hello"
        }
    )

    assert response.status_code == 401


def test_chat_rejects_invalid_user_key(client):
    response = client.post(
        "/chat",
        headers={"X-User-Key": "invalid-key"},
        json={
            "purpose": "testing",
            "message": "Hello"
        }
    )

    assert response.status_code == 401


def test_chat_without_consent(client, admin_headers):
    api_key = register_test_user(
        client, admin_headers, "pytest-no-consent"
    )

    response = client.post(
        "/chat",
        headers={"X-User-Key": api_key},
        json={
            "purpose": "testing",
            "message": "Hello"
        }
    )

    assert response.status_code == 403


def test_chat_with_consent(client, admin_headers):
    user_id = "pytest-chat-user"

    api_key = register_test_user(
        client, admin_headers, user_id
    )

    consent = grant_test_consent(client, api_key)
    assert consent.status_code == 200

    response = client.post(
        "/chat",
        headers={"X-User-Key": api_key},
        json={
            "purpose": "testing",
            "message": "My phone number is 9876543210"
        }
    )

    assert response.status_code == 200


def test_chat_ignores_client_supplied_user_id(
    client, admin_headers
):
    actual_user = "authenticated-user"
    other_user = "another-user"

    api_key = register_test_user(
        client, admin_headers, actual_user
    )

    consent = grant_test_consent(client, api_key)
    assert consent.status_code == 200

    response = client.post(
        "/chat",
        headers={"X-User-Key": api_key},
        json={
            "user_id": other_user,
            "purpose": "testing",
            "message": "Hello"
        }
    )

    assert response.status_code == 200

    audit = client.get(
        f"/audit/{actual_user}",
        headers=admin_headers
    )

    assert audit.status_code == 200
    assert any(
        log["status"] == "SUCCESS"
        for log in audit.json()
    )

    other_audit = client.get(
        f"/audit/{other_user}",
        headers=admin_headers
    )

    assert other_audit.status_code == 200
    assert other_audit.json() == []


# --------------------------------------------------
# CONSENT MANAGEMENT TESTS
# --------------------------------------------------

def test_consent_workflow(client, admin_headers):
    user_id = "pytest-consent-user"

    api_key = register_test_user(
        client, admin_headers, user_id
    )

    headers = {"X-User-Key": api_key}

    # Grant consent
    grant = grant_test_consent(client, api_key)
    assert grant.status_code == 200

    # Check active consent
    status = client.get(
        "/consent/status",
        headers=headers
    )

    assert status.status_code == 200
    assert status.json()["count"] == 1

    # Check consent history
    history = client.get(
        "/consent/history",
        headers=headers
    )

    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["granted"] is True


def test_consent_withdrawal(client, admin_headers):
    user_id = "pytest-withdraw-user"

    api_key = register_test_user(
        client, admin_headers, user_id
    )

    headers = {"X-User-Key": api_key}

    # Grant consent
    grant = grant_test_consent(client, api_key)
    assert grant.status_code == 200

    # Withdraw consent
    withdraw = client.post(
        "/consent/withdraw",
        headers=headers,
        json={"purpose": "testing"}
    )

    assert withdraw.status_code == 200
    assert withdraw.json()["withdrawn_records"] == 1

    # Verify consent is inactive
    status = client.get(
        "/consent/status",
        headers=headers
    )

    assert status.status_code == 200
    assert status.json()["count"] == 0

    # Verify history is preserved
    history = client.get(
        "/consent/history",
        headers=headers
    )

    assert history.status_code == 200
    assert history.json()[0]["granted"] is False
    assert history.json()[0]["withdrawn_at"] is not None

    # Chat must be blocked after withdrawal
    chat = client.post(
        "/chat",
        headers=headers,
        json={
            "purpose": "testing",
            "message": "Hello"
        }
    )

    assert chat.status_code == 403


def test_consent_requires_user_key(client):
    response = client.get("/consent/status")
    assert response.status_code == 401


def test_consent_rejects_invalid_user_key(client):
    response = client.get(
        "/consent/history",
        headers={"X-User-Key": "invalid-key"}
    )

    assert response.status_code == 401


def test_users_cannot_access_each_others_consent(
    client, admin_headers
):
    key_a = register_test_user(
        client, admin_headers, "consent-user-a"
    )

    key_b = register_test_user(
        client, admin_headers, "consent-user-b"
    )

    grant = grant_test_consent(client, key_a)
    assert grant.status_code == 200

    headers_b = {"X-User-Key": key_b}

    status_b = client.get(
        "/consent/status",
        headers=headers_b
    )

    assert status_b.status_code == 200
    assert status_b.json()["count"] == 0

    history_b = client.get(
        "/consent/history",
        headers=headers_b
    )

    assert history_b.status_code == 200
    assert history_b.json() == []


# --------------------------------------------------
# DATA ERASURE TESTS
# --------------------------------------------------

def test_erasure_requires_admin_key(client):
    response = client.delete("/erase/pytest-user")
    assert response.status_code in (401, 403)


def test_erasure_deletes_user_records(client, admin_headers):
    user_id = "pytest-erase-user"

    api_key = register_test_user(
        client, admin_headers, user_id
    )

    consent = grant_test_consent(client, api_key)
    assert consent.status_code == 200

    # Create an audit record through a successful chat.
    chat = client.post(
        "/chat",
        headers={"X-User-Key": api_key},
        json={
            "purpose": "testing",
            "message": "Hello"
        }
    )
    assert chat.status_code == 200

    response = client.delete(
        f"/erase/{user_id}",
        headers=admin_headers
    )

    assert response.status_code == 200

    result = response.json()

    assert result["success"] is True
    assert result["consent_records_deleted"] >= 1
    assert result["audit_records_deleted"] >= 1
    assert result["credentials_deleted"] == 1

    # Verify audit records are gone.
    audit = client.get(
        f"/audit/{user_id}",
        headers=admin_headers
    )

    assert audit.status_code == 200
    assert audit.json() == []

    # Verify old API key no longer works.
    old_key_response = client.get(
        "/consent/status",
        headers={"X-User-Key": api_key}
    )

    assert old_key_response.status_code == 401
# --------------------------------------------------
# API KEY ROTATION TEST
# --------------------------------------------------

def test_user_can_rotate_api_key(client, admin_headers):
    user_id = "rotation-test-user"

    old_key = register_test_user(
        client,
        admin_headers,
        user_id
    )

    response = client.post(
        "/users/rotate-key",
        headers={"X-User-Key": old_key}
    )

    assert response.status_code == 200

    new_key = response.json()["api_key"]

    assert new_key
    assert new_key != old_key

    # Old key should no longer work
    old_key_response = client.get(
        "/consent/status",
        headers={"X-User-Key": old_key}
    )

    assert old_key_response.status_code == 401

    # New key should work
    new_key_response = client.get(
        "/consent/status",
        headers={"X-User-Key": new_key}
    )

    assert new_key_response.status_code == 200

def test_admin_can_revoke_user_key(client, admin_headers):
    user_id = "revoke-test-user"

    api_key = register_test_user(
        client, admin_headers, user_id
    )

    response = client.delete(
        f"/users/{user_id}/key",
        headers=admin_headers
    )

    assert response.status_code == 200

    # Revoked key must no longer authenticate.
    auth_response = client.get(
        "/consent/status",
        headers={"X-User-Key": api_key}
    )

    assert auth_response.status_code == 401

def test_audit_logs_do_not_expose_raw_sensitive_data(
    client, admin_headers
):
    user_id = "audit-privacy-user"

    api_key = register_test_user(
        client, admin_headers, user_id
    )

    grant = grant_test_consent(client, api_key)
    assert grant.status_code == 200

    chat = client.post(
        "/chat",
        headers={"X-User-Key": api_key},
        json={
            "purpose": "testing",
            "message": "My phone number is 9876543210"
        }
    )

    assert chat.status_code == 200

    audit = client.get(
        f"/audit/{user_id}",
        headers=admin_headers
    )

    assert audit.status_code == 200
    assert len(audit.json()) > 0

    for record in audit.json():
        assert "message" not in record
        assert "prompt" not in record
        assert "api_key" not in record
        assert "raw_message" not in record