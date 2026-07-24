import json

from gongzhi_review.llm import (
    IssueNarrative,
    MockProvider,
    OllamaProvider,
    OpenAICompatibleProvider,
    get_provider,
    get_provider_status,
)


class FakeResponse:
    def __init__(self, payload: dict):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def test_mock_provider_classifies_and_summarizes():
    provider = MockProvider()
    classification = provider.classify_discipline("A-PLAN-001 architecture.svg")
    narrative = provider.explain_issue("Missing sheet number", "high")
    summary = provider.report_summary(3)

    assert classification.discipline == "architecture"
    assert classification.confidence > 0.8
    assert narrative.metadata.provider == "mock"
    assert "Missing sheet number" in narrative.summary
    assert "3" in summary.summary


def test_get_provider_defaults_to_mock(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert isinstance(get_provider(), MockProvider)


def test_provider_status_reports_mock_fallback_for_missing_openai_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://local.test/v1")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    status = get_provider_status()

    assert status.provider == "mock"
    assert status.configured_provider == "openai"
    assert status.fallback_used is True
    assert "OPENAI_API_KEY" in (status.fallback_reason or "")


def test_openai_compatible_provider_validates_json_response(monkeypatch):
    def fake_urlopen(request, timeout):
        assert request.full_url == "http://local.test/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-key"
        return FakeResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "summary": "Structured explanation",
                                    "recommendation": "Review the marked drawing evidence.",
                                }
                            )
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = OpenAICompatibleProvider(base_url="http://local.test/v1", api_key="test-key", model="demo")

    result = provider.explain_issue("Door conflict", "high")

    assert isinstance(result, IssueNarrative)
    assert result.summary == "Structured explanation"
    assert result.metadata.provider == "openai"
    assert result.metadata.fallback_used is False


def test_openai_compatible_provider_falls_back_without_key():
    provider = OpenAICompatibleProvider(base_url="http://local.test/v1", api_key="", model="demo")

    result = provider.explain_issue("Door conflict", "high")

    assert result.metadata.provider == "openai"
    assert result.metadata.fallback_used is True
    assert "OPENAI_API_KEY" in (result.metadata.raw_error or "")
    assert "Door conflict" in result.summary


def test_openai_compatible_provider_falls_back_on_invalid_json(monkeypatch):
    def fake_urlopen(request, timeout):
        return FakeResponse({"choices": [{"message": {"content": "not-json"}}]})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = OpenAICompatibleProvider(base_url="http://local.test/v1", api_key="test-key", model="demo")

    result = provider.report_summary(5)

    assert result.metadata.fallback_used is True
    assert "invalid JSON" in (result.metadata.raw_error or "")
    assert "5" in result.summary


def test_ollama_provider_validates_json_response(monkeypatch):
    def fake_urlopen(request, timeout):
        assert request.full_url == "http://ollama.test/api/generate"
        return FakeResponse(
            {
                "response": json.dumps(
                    {
                        "discipline": "electrical",
                        "confidence": 0.88,
                        "reason": "Electrical symbols and E-plan filename.",
                    }
                )
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = OllamaProvider(base_url="http://ollama.test", model="demo")

    result = provider.classify_discipline("E-PLAN-001.svg", "")

    assert result.discipline == "electrical"
    assert result.metadata.provider == "ollama"
    assert result.metadata.fallback_used is False


def test_openai_vision_provider_sends_image_payload(monkeypatch, tmp_path):
    image = tmp_path / "slice.png"
    image.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    def fake_urlopen(request, timeout):
        body = json.loads(request.data.decode("utf-8"))
        content = body["messages"][1]["content"]
        assert isinstance(content, list)
        assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")
        return FakeResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "verdict": "supports_issue",
                                    "confidence": 0.8,
                                    "observations": ["marked region visible"],
                                    "recommendation": "Review the marked area.",
                                }
                            )
                        }
                    }
                ]
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = OpenAICompatibleProvider(base_url="http://local.test/v1", api_key="test-key", model="demo")

    result = provider.verify_region("Door conflict", str(image), [0, 0, 1, 1])

    assert result.verdict == "supports_issue"
    assert result.metadata.provider == "openai"


def test_ollama_vision_provider_sends_image_payload(monkeypatch, tmp_path):
    image = tmp_path / "slice.png"
    image.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    def fake_urlopen(request, timeout):
        body = json.loads(request.data.decode("utf-8"))
        assert body["images"]
        return FakeResponse(
            {
                "response": json.dumps(
                    {
                        "verdict": "uncertain",
                        "confidence": 0.5,
                        "observations": ["image received"],
                        "recommendation": "Manual review required.",
                    }
                )
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = OllamaProvider(base_url="http://ollama.test", model="demo")

    result = provider.verify_region("Door conflict", str(image), [0, 0, 1, 1])

    assert result.verdict == "uncertain"
    assert result.metadata.provider == "ollama"
