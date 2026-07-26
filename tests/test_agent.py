from unittest.mock import MagicMock
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from meridian.storage.db import Base
from meridian.github.models import EngineeringEvent
from meridian.storage.repository import save_engineering_event, save_risk_assessment
from meridian.agent.handler import handle_conversational_message, extract_pr_number


@pytest.fixture(autouse=True)
def setup_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_extract_pr_number():
    assert extract_pr_number("Why did you flag PR #12?") == 12
    assert extract_pr_number("Why was PR 45 flagged?") == 45
    assert extract_pr_number("tell me about #99") == 99
    assert extract_pr_number("Anything important today?") is None


def test_why_flagged_intent_success(setup_db):
    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=12,
        head_sha="a1b2c3d4",
        base_sha="12345678",
        title="Refactor session token validation",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/12",
        ci_status="failure",
    )
    db_ev = save_engineering_event(event, db=setup_db)
    save_risk_assessment(
        event_id=db_ev.id,
        severity="HIGH",
        summary="Auth refactor with failing CI",
        reason="Security-sensitive auth code modified and CI is failing",
        affected_areas=["auth/session"],
        recommended_action="Review before merge",
        db=setup_db,
    )

    mock_msg = MagicMock()
    mock_msg.text = "Why did you flag PR #12?"
    mock_msg.sender = {"name": "Charlie"}
    mock_msg.channel = "slack"

    handle_conversational_message(mock_msg, db=setup_db)

    mock_msg.reply.assert_called_once()
    reply_text = mock_msg.reply.call_args[0][0]

    assert "PR #12" in reply_text
    assert "HIGH" in reply_text
    assert "Security-sensitive auth code modified" in reply_text
    assert "auth/session" in reply_text
    assert "Review before merge" in reply_text


def test_important_today_intent_success(setup_db):
    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=15,
        head_sha="5555",
        base_sha="0000",
        title="Update payment provider",
        author="dave",
        url="https://github.com/praju120056/meridian-demo/pull/15",
    )
    db_ev = save_engineering_event(event, db=setup_db)
    save_risk_assessment(
        event_id=db_ev.id,
        severity="HIGH",
        summary="Payment API changes",
        reason="Crypto and payment provider modified",
        affected_areas=["payments"],
        recommended_action="Urgent review",
        db=setup_db,
    )

    mock_msg = MagicMock()
    mock_msg.text = "Anything important today?"
    mock_msg.sender = {"name": "Eve"}
    mock_msg.channel = "slack"

    handle_conversational_message(mock_msg, db=setup_db)

    mock_msg.reply.assert_called_once()
    reply_text = mock_msg.reply.call_args[0][0]

    assert "PR #15" in reply_text
    assert "HIGH" in reply_text
    assert "Update payment provider" in reply_text


def test_fallback_intent(setup_db):
    mock_msg = MagicMock()
    mock_msg.text = "Can you write code for me?"
    mock_msg.sender = {"name": "Frank"}
    mock_msg.channel = "slack"

    handle_conversational_message(mock_msg, db=setup_db)

    mock_msg.reply.assert_called_once()
    reply_text = mock_msg.reply.call_args[0][0]

    assert "Meridian" in reply_text
    assert "Why did you flag PR #12?" in reply_text
