import pytest
from fastapi import HTTPException

import app.proxy as proxy


def test_provider_timeout_returns_504(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")

    def raise_timeout(message):
        raise proxy.ProviderTimeoutError()

    monkeypatch.setattr(proxy, "openai_llm", raise_timeout)

    with pytest.raises(HTTPException) as error:
        proxy.process_llm_request("Hello")

    assert error.value.status_code == 504


def test_provider_unavailable_returns_503(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")

    def raise_unavailable(message):
        raise proxy.ProviderUnavailableError()

    monkeypatch.setattr(proxy, "openai_llm", raise_unavailable)

    with pytest.raises(HTTPException) as error:
        proxy.process_llm_request("Hello")

    assert error.value.status_code == 503


def test_provider_failure_returns_502(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")

    def raise_error(message):
        raise RuntimeError("Internal provider details")

    monkeypatch.setattr(proxy, "openai_llm", raise_error)

    with pytest.raises(HTTPException) as error:
        proxy.process_llm_request("Hello")

    assert error.value.status_code == 502
    assert "Internal provider details" not in error.value.detail


def test_timeout_configuration_is_bounded(monkeypatch):
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "500")

    assert proxy.get_timeout() == 120.0


def test_invalid_timeout_uses_default(monkeypatch):
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "invalid")

    assert proxy.get_timeout() == 20.0