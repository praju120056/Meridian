import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from meridian.storage.db import Base
from meridian.github.models import EngineeringEvent
from meridian.storage.repository import (
    save_engineering_event,
    get_event_by_pr,
    save_risk_assessment,
    get_assessment_for_pr,
    get_recent_assessments,
    is_notification_duplicate,
    record_notification,
    register_active_conversation,
    get_active_conversations,
)


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_save_and_get_engineering_event(db_session):
    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=12,
        head_sha="a1b2c3d4e5f678901234567890abcdef12345678",
        base_sha="1234567890abcdef1234567890abcdef12345678",
        title="Refactor auth tokens",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/12",
        changed_files=["src/auth/session.py", "tests/auth/test_session.py"],
        ci_status="failure",
    )

    saved_event = save_engineering_event(event, db=db_session)
    assert saved_event.id is not None
    assert saved_event.pr_number == 12
    assert saved_event.changed_files == ["src/auth/session.py", "tests/auth/test_session.py"]

    fetched = get_event_by_pr("praju120056/meridian-demo", 12, db=db_session)
    assert fetched is not None
    assert fetched.id == saved_event.id
    assert fetched.head_sha == "a1b2c3d4e5f678901234567890abcdef12345678"


def test_save_and_get_risk_assessment(db_session):
    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=12,
        head_sha="a1b2c3d4e5f678901234567890abcdef12345678",
        base_sha="1234567890abcdef1234567890abcdef12345678",
        title="Refactor auth tokens",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/12",
    )
    saved_event = save_engineering_event(event, db=db_session)

    assessment = save_risk_assessment(
        event_id=saved_event.id,
        severity="HIGH",
        summary="Security sensitive auth code modified",
        reason="Authentication logic modified and CI failing",
        affected_areas=["auth", "session"],
        recommended_action="Review auth tests before merge",
        confidence=0.95,
        ai_status="success",
        db=db_session,
    )

    assert assessment.id is not None
    assert assessment.severity == "HIGH"
    assert assessment.affected_areas == ["auth", "session"]

    fetched_assessment = get_assessment_for_pr("praju120056/meridian-demo", 12, db=db_session)
    assert fetched_assessment is not None
    assert fetched_assessment.severity == "HIGH"
    assert fetched_assessment.summary == "Security sensitive auth code modified"


def test_get_recent_assessments_filter(db_session):
    event = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=1,
        head_sha="1111",
        base_sha="0000",
        title="Docs change",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/1",
    )
    ev1 = save_engineering_event(event, db=db_session)

    save_risk_assessment(
        event_id=ev1.id,
        severity="LOW",
        summary="Docs change",
        reason="Routine docs update",
        affected_areas=["docs"],
        recommended_action="Auto approve",
        db=db_session,
    )

    event2 = EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=2,
        head_sha="2222",
        base_sha="0000",
        title="Auth refactor",
        author="bob",
        url="https://github.com/praju120056/meridian-demo/pull/2",
    )
    ev2 = save_engineering_event(event2, db=db_session)

    save_risk_assessment(
        event_id=ev2.id,
        severity="HIGH",
        summary="Auth failure",
        reason="Sensitive auth changed",
        affected_areas=["auth"],
        recommended_action="Urgent review",
        db=db_session,
    )

    # Filter min_severity=MEDIUM -> should only return HIGH (not LOW)
    recent_medium = get_recent_assessments(hours=24, min_severity="MEDIUM", db=db_session)
    assert len(recent_medium) == 1
    assert recent_medium[0].severity == "HIGH"


def test_notification_deduplication(db_session):
    dedup_key = "praju120056/meridian-demo#PR12@a1b2c3d:slack:HIGH"

    assert not is_notification_duplicate(dedup_key, db=db_session)

    record_notification(
        assessment_id=1,
        channel="slack",
        conversation_id="conv_123",
        dedup_key=dedup_key,
        status="sent",
        db=db_session,
    )

    assert is_notification_duplicate(dedup_key, db=db_session)


def test_active_conversations_registration(db_session):
    conv1 = register_active_conversation(channel="slack", conversation_id="C12345", db=db_session)
    assert conv1.conversation_id == "C12345"

    conversations = get_active_conversations(channel="slack", db=db_session)
    assert len(conversations) == 1
    assert conversations[0].conversation_id == "C12345"
