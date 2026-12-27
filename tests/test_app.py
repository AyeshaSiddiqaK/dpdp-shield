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


def register_test_user(client, admin_headers, user_id):
    response = client.post(
        "/users/register",
        headers=admin_headers,
        json={"user_id": user_id}
    )

    assert response.status_code == 200
    return response.json()["api_key"]


def grant_test_consent(client, admin_headers, user_id):
    return client.post(
        "/consent/grant",
        headers=admin_headers,
        json={
            "user_id": user_id,
            "purpose": "testing",
            "notice_version": "1.0"
        }
    )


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
    register_test_user(client, admin_headers, "duplicate-user")

    response = client.post(
        "/users/register",
        headers=admin_headers,
        json={"user_id": "duplicate-user"}
    )

    assert response.status_code == 409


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

    grant_test_consent(client, admin_headers, user_id)

    response = client.post(
        "/chat",
        headers={"X-User-Key": api_key},
        json={
            "purpose": "testing",
            "message": "My phone number is 9876543210"
        }
    )

    assert response.status_code == 200


def test_chat_ignores_client_supplied_user_id(client, admin_headers):
    actual_user = "authenticated-user"
    other_user = "another-user"

    api_key = register_test_user(
        client, admin_headers, actual_user
    )

    grant_test_consent(client, admin_headers, actual_user)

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

    assert other_audit.json() == []


def test_erasure_requires_admin_key(client):
    assert client.delete(
        "/erase/pytest-user"
    ).status_code in (401, 403)


def test_consent_workflow(client, admin_headers):
    response = grant_test_consent(
        client, admin_headers, "pytest-consent-user"
    )

    assert response.status_code == 200


def test_consent_withdrawal(client, admin_headers):
    user_id = "pytest-withdraw-user"

    grant_test_consent(client, admin_headers, user_id)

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

    api_key = register_test_user(
        client, admin_headers, user_id
    )

    grant_test_consent(client, admin_headers, user_id)

    response = client.delete(
        f"/erase/{user_id}",
        headers=admin_headers
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["consent_records_deleted"] >= 1
    assert response.json()["credentials_deleted"] == 1

    # Old API key must no longer authenticate.
    chat = client.post(
        "/chat",
        headers={"X-User-Key": api_key},
        json={
            "purpose": "testing",
            "message": "Hello"
        }
    )

    assert chat.status_code == 401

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

    # Old key must no longer work.
    old_response = client.post(
        "/chat",
        json={
            "message": "Hello",
            "purpose": "testing"
        },
        headers={"X-User-Key": old_key}
    )

    assert old_response.status_code == 401

    # New key authenticates, but consent is still required.
    new_response = client.post(
        "/chat",
        json={
            "message": "Hello",
            "purpose": "testing"
        },
        headers={"X-User-Key": new_key}
    )

    assert new_response.status_code == 403


def test_user_cannot_rotate_key_without_valid_key(client):
    response = client.post("/users/rotate-key")

    assert response.status_code == 401


def test_admin_can_revoke_user_key(client, admin_headers):
    user_id = "revocation-test-user"

    api_key = register_test_user(
        client,
        admin_headers,
        user_id
    )

    response = client.delete(
        f"/users/{user_id}/key",
        headers=admin_headers
    )

    assert response.status_code == 200

    # Revoked key must no longer authenticate.
    chat_response = client.post(
        "/chat",
        json={
            "message": "Hello",
            "purpose": "testing"
        },
        headers={"X-User-Key": api_key}
    )

    assert chat_response.status_code == 401


def test_user_can_register_again_after_revocation(
    client,
    admin_headers
):
    user_id = "reregister-test-user"

    old_key = register_test_user(
        client,
        admin_headers,
        user_id
    )

    revoke_response = client.delete(
        f"/users/{user_id}/key",
        headers=admin_headers
    )

    assert revoke_response.status_code == 200

    new_key = register_test_user(
        client,
        admin_headers,
        user_id
    )

    assert new_key
    assert new_key != old_key

def test_rate_limit_blocks_excessive_user_requests(client):

    fake_api_key = "rate-limit-test-key"

    headers = {
        "X-User-Key": fake_api_key
    }

    response = None

    # The per-user limit is 60 requests per minute.
    for _ in range(61):

        response = client.post(
            "/chat",
            json={
                "message": "Hello",
                "purpose": "testing"
            },
            headers=headers
        )

        if response.status_code == 429:
            break

    assert response is not None
    assert response.status_code == 429

    assert "Retry-After" in response.headers


def test_rate_limit_does_not_block_health_endpoint(client):

    for _ in range(5):
        response = client.get("/health")

        assert response.status_code == 200