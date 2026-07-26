from unittest.mock import MagicMock
import pytest
from meridian.github.models import EngineeringEvent
from meridian.llm.client import LLMRiskAssessmentSchema, GeminiLLMClient


def test_llm_schema_validation():
    data = {
        "severity_candidate": "HIGH",
        "summary": "Session validation refactor",
        "reason": "Security sensitive auth code modified",
        "affected_areas": ["auth", "session"],
        "recommended_action": "Review auth tests before merge",
        "confidence": 0.95,
        "signals": ["sensitive_path", "ci_failure"],
    }

    schema = LLMRiskAssessmentSchema.model_validate(data)
    assert schema.severity_candidate == "HIGH"
    assert schema.summary == "Session validation refactor"
    assert schema.confidence == 0.95


def test_gemini_client_fallback_when_no_api_key():
    client = GeminiLLMClient(api_key="")
    assert not client.is_available()

    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=12,
        head_sha="a1b2c3d4",
        base_sha="12345678",
        title="Test PR",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/12",
    )

    assessment = client.analyze_pr(event)
    assert assessment is None


def test_gemini_client_success_mock():
    mock_client = GeminiLLMClient(api_key="test_key")

    mock_response = MagicMock()
    mock_response.text = """{
        "severity_candidate": "HIGH",
        "summary": "Refactored auth session tokens",
        "reason": "Sensitive auth logic updated with failing tests",
        "affected_areas": ["auth"],
        "recommended_action": "Do not merge without security review",
        "confidence": 0.98,
        "signals": ["auth_changed"]
    }"""

    mock_client._client = MagicMock()
    mock_client._client.models.generate_content.return_value = mock_response

    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=12,
        head_sha="a1b2c3d4",
        base_sha="12345678",
        title="Test PR",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/12",
        changed_files=["src/auth/session.py"],
    )

    assessment = mock_client.analyze_pr(event)

    assert assessment is not None
    assert assessment.severity_candidate == "HIGH"
    assert assessment.summary == "Refactored auth session tokens"
    assert assessment.confidence == 0.98
