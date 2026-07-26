from unittest.mock import MagicMock
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from caspian_sdk import Message
from meridian.storage.db import Base
from meridian.github.models import EngineeringEvent
from meridian.storage.repository import (
    save_engineering_event,
    save_risk_assessment,
    register_active_conversation,
)
from meridian.communication.routing import dispatch_proactive_alert
from meridian.agent.handler import handle_conversational_message


@pytest.fixture(autouse=True)
def setup_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_telegram_high_alert_routing(setup_db):
    register_active_conversation(channel="slack", conversation_id="conv_slack_999", db=setup_db)
    register_active_conversation(channel="telegram", conversation_id="conv_tg_888", db=setup_db)

    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=99,
        head_sha="99998888",
        base_sha="11112222",
        title="Critical auth vulnerability fix",
        author="security-bot",
        url="https://github.com/praju120056/meridian-demo/pull/99",
        ci_status="failure",
    )
    db_ev = save_engineering_event(event, db=setup_db)
    assessment = save_risk_assessment(
        event_id=db_ev.id,
        severity="HIGH",
        summary="Critical security patch failing CI",
        reason="Security path changed + CI failure",
        affected_areas=["auth", "security"],
        recommended_action="Immediate review",
        db=setup_db,
    )

    mock_caspian = MagicMock()
    sent = dispatch_proactive_alert(event, assessment, caspian_client=mock_caspian, db=setup_db)

    assert "slack" in sent
    assert "telegram" in sent
    assert mock_caspian.send_message.call_count == 2


def test_telegram_inbound_query_handling(setup_db):
    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=99,
        head_sha="99998888",
        base_sha="11112222",
        title="Critical auth vulnerability fix",
        author="security-bot",
        url="https://github.com/praju120056/meridian-demo/pull/99",
        ci_status="failure",
    )
    db_ev = save_engineering_event(event, db=setup_db)
    save_risk_assessment(
        event_id=db_ev.id,
        severity="HIGH",
        summary="Critical security patch failing CI",
        reason="Security path changed + CI failure",
        affected_areas=["auth", "security"],
        recommended_action="Immediate review",
        db=setup_db,
    )

    # Inbound Telegram message to Meridian
    mock_msg = MagicMock(spec=Message)
    mock_msg.text = "Why was PR 99 flagged?"
    mock_msg.sender = {"name": "SecurityLead"}
    mock_msg.channel = "telegram"
    mock_msg.conversation_id = "conv_tg_888"

    handle_conversational_message(mock_msg, db=setup_db)

    mock_msg.reply.assert_called_once()
    reply_text = mock_msg.reply.call_args[0][0]

    assert "PR #99" in reply_text
    assert "HIGH" in reply_text
    assert "Security path changed + CI failure" in reply_text
