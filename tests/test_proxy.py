from app import proxy


def test_prompt_is_masked_before_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")

    captured = {}

    def fake_provider(message):
        captured["message"] = message
        return "Safe response"

    monkeypatch.setattr(proxy, "mock_llm", fake_provider)

    result = proxy.process_llm_request(
        "My Aadhaar number is 1234 5678 9012"
    )

    assert "1234 5678 9012" not in captured["message"]
    assert "<AADHAAR_1>" in captured["message"]
    assert result["pii_detected"] == 1


def test_provider_response_is_masked(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")

    def fake_provider(message):
        return "Contact number: 9876543210"

    monkeypatch.setattr(proxy, "mock_llm", fake_provider)

    result = proxy.process_llm_request("Hello")

    assert "9876543210" not in result["response"]
    assert result["response_pii_detected"] == 1
    assert "PHONE" in result["response_pii_types"]
