from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.rate_limit import RateLimitMiddleware
from app.request_limits import RequestSizeLimitMiddleware


def test_invalid_rate_limit_environment_uses_defaults(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_USER", "not-a-number")
    monkeypatch.setenv("RATE_LIMIT_IP", "also-invalid")

    middleware = RateLimitMiddleware(FastAPI())

    assert middleware.user_limit == 60
    assert middleware.ip_limit == 300


def test_rate_limit_environment_is_bounded(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_USER", "0")
    monkeypatch.setenv("RATE_LIMIT_IP", "999999999999")

    middleware = RateLimitMiddleware(FastAPI())

    assert middleware.user_limit == 1
    assert middleware.ip_limit == 1_000_000


def test_request_size_limit_returns_413(monkeypatch):
    monkeypatch.setenv("MAX_REQUEST_BODY_BYTES", "1024")
    app = FastAPI()
    app.add_middleware(RequestSizeLimitMiddleware)

    @app.post("/echo")
    def echo(payload: dict):
        return {"received": True}

    client = TestClient(app)
    response = client.post("/echo", json={"message": "x" * 2000})

    assert response.status_code == 413
    assert response.json()["detail"] == "Request body exceeds the allowed size."


def test_request_size_limit_allows_small_request(monkeypatch):
    monkeypatch.setenv("MAX_REQUEST_BODY_BYTES", "1024")
    app = FastAPI()
    app.add_middleware(RequestSizeLimitMiddleware)

    @app.post("/echo")
    def echo(payload: dict):
        return {"received": True}

    response = TestClient(app).post("/echo", json={"message": "hello"})
    assert response.status_code == 200
    assert response.json() == {"received": True}

def test_request_size_limit_is_bounded(monkeypatch):
    monkeypatch.setenv("MAX_REQUEST_BODY_BYTES", "999999999")

    middleware = RequestSizeLimitMiddleware(FastAPI())

    assert middleware.max_bytes == 1_048_576