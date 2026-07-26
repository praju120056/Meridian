from unittest.mock import MagicMock
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from meridian.storage.db import Base
from meridian.github.models import EngineeringEvent
from meridian.storage.repository import (
    save_engineering_event,
    save_risk_assessment,
    register_active_conversation,
)
from meridian.communication.routing import dispatch_proactive_alert, build_alert_blocks


@pytest.fixture(autouse=True)
def setup_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_build_alert_blocks():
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
    assessment = MagicMock()
    assessment.severity = "HIGH"
    assessment.reason = "Auth modified + CI failure"
    assessment.affected_areas = ["auth/session"]
    assessment.recommended_action = "Review before merge"

    blocks_list = build_alert_blocks(event, assessment)
    assert len(blocks_list) == 6
    assert blocks_list[0]["text"] == "PR #12 — HIGH"


def test_dispatch_low_severity_persisted_only(setup_db):
    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=1,
        head_sha="1111",
        base_sha="0000",
        title="Docs update",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/1",
    )
    db_ev = save_engineering_event(event, db=setup_db)
    assessment = save_risk_assessment(
        event_id=db_ev.id,
        severity="LOW",
        summary="Docs change",
        reason="Routine docs",
        affected_areas=["docs"],
        recommended_action="Auto approve",
        db=setup_db,
    )

    mock_client = MagicMock()
    sent = dispatch_proactive_alert(event, assessment, caspian_client=mock_client, db=setup_db)

    assert sent == []
    mock_client.send_message.assert_not_called()


def test_dispatch_medium_severity_routes_to_slack(setup_db):
    register_active_conversation(channel="slack", conversation_id="conv_slack_123", db=setup_db)

    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=2,
        head_sha="2222",
        base_sha="0000",
        title="Large refactor",
        author="bob",
        url="https://github.com/praju120056/meridian-demo/pull/2",
    )
    db_ev = save_engineering_event(event, db=setup_db)
    assessment = save_risk_assessment(
        event_id=db_ev.id,
        severity="MEDIUM",
        summary="Large change",
        reason="Many files changed",
        affected_areas=["core"],
        recommended_action="Review code",
        db=setup_db,
    )

    mock_client = MagicMock()
    sent = dispatch_proactive_alert(event, assessment, caspian_client=mock_client, db=setup_db)

    assert "slack" in sent
    mock_client.send_message.assert_called_once()


def test_dispatch_high_severity_routes_to_slack_and_telegram(setup_db):
    register_active_conversation(channel="slack", conversation_id="conv_slack_123", db=setup_db)
    register_active_conversation(channel="telegram", conversation_id="conv_tg_456", db=setup_db)

    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=12,
        head_sha="a1b2c3d4",
        base_sha="12345678",
        title="Refactor auth session",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/12",
        ci_status="failure",
    )
    db_ev = save_engineering_event(event, db=setup_db)
    assessment = save_risk_assessment(
        event_id=db_ev.id,
        severity="HIGH",
        summary="Auth failure",
        reason="Sensitive auth changed + CI failure",
        affected_areas=["auth"],
        recommended_action="Urgent review",
        db=setup_db,
    )

    mock_client = MagicMock()
    sent = dispatch_proactive_alert(event, assessment, caspian_client=mock_client, db=setup_db)

    assert "slack" in sent
    assert "telegram" in sent
    assert mock_client.send_message.call_count == 2
