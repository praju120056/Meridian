from unittest.mock import MagicMock
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from meridian.storage.db import Base
from meridian.github.models import EngineeringEvent
from meridian.storage.repository import save_engineering_event
from meridian.analysis.pipeline import analyze_pull_request, resolve_final_severity
from meridian.llm.client import GeminiLLMClient, LLMRiskAssessmentSchema


@pytest.fixture(autouse=True)
def setup_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_resolve_final_severity():
    assert resolve_final_severity("LOW", "LOW") == "LOW"
    assert resolve_final_severity("LOW", "MEDIUM") == "MEDIUM"
    assert resolve_final_severity("MEDIUM", "LOW") == "MEDIUM"
    assert resolve_final_severity("HIGH", "LOW") == "HIGH"
    assert resolve_final_severity("MEDIUM", "HIGH") == "HIGH"


def test_pipeline_with_llm_success(setup_db):
    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=12,
        head_sha="a1b2c3d4",
        base_sha="12345678",
        title="Refactor auth session",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/12",
        changed_files=["src/auth/session.py"],
        ci_status="failure",
    )
    db_event = save_engineering_event(event, db=setup_db)

    # Mock LLM Client
    mock_llm = MagicMock(spec=GeminiLLMClient)
    mock_llm.analyze_pr.return_value = LLMRiskAssessmentSchema(
        severity_candidate="HIGH",
        summary="Auth refactor with failing CI",
        reason="Security path changed and tests failing",
        affected_areas=["auth", "session"],
        recommended_action="Block merge",
        confidence=0.99,
        signals=["auth", "ci_fail"],
    )

    assessment, det_result = analyze_pull_request(event, db_event.id, llm_client=mock_llm)

    assert assessment.severity == "HIGH"
    assert assessment.ai_status == "success"
    assert assessment.summary == "Auth refactor with failing CI"
    assert assessment.affected_areas == ["auth", "session"]


def test_pipeline_with_llm_failure_fallback(setup_db):
    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=12,
        head_sha="a1b2c3d4",
        base_sha="12345678",
        title="Refactor auth session",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/12",
        changed_files=["src/auth/session.py"],
        ci_status="failure",
    )
    db_event = save_engineering_event(event, db=setup_db)

    # Mock LLM Client returning None (e.g. API error or network failure)
    mock_llm = MagicMock(spec=GeminiLLMClient)
    mock_llm.analyze_pr.return_value = None

    assessment, det_result = analyze_pull_request(event, db_event.id, llm_client=mock_llm)

    # Should fallback to deterministic severity (HIGH because sensitive path + CI failure)
    assert assessment.severity == "HIGH"
    assert assessment.ai_status == "failed_fallback"
    assert "src/auth/session.py" in assessment.affected_areas


def test_pipeline_prevents_downgrade_of_deterministic_high(setup_db):
    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=12,
        head_sha="a1b2c3d4",
        base_sha="12345678",
        title="Refactor auth session",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/12",
        changed_files=["src/auth/session.py"],
        ci_status="failure",
    )
    db_event = save_engineering_event(event, db=setup_db)

    # Mock LLM Client incorrectly returning LOW
    mock_llm = MagicMock(spec=GeminiLLMClient)
    mock_llm.analyze_pr.return_value = LLMRiskAssessmentSchema(
        severity_candidate="LOW",
        summary="Seems fine to LLM",
        reason="LLM misjudgment",
        affected_areas=["auth"],
        recommended_action="Pass",
        confidence=0.5,
    )

    assessment, det_result = analyze_pull_request(event, db_event.id, llm_client=mock_llm)

    # Final severity MUST stay HIGH due to deterministic rule
    assert assessment.severity == "HIGH"
