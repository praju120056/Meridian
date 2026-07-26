import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from meridian.github.models import EngineeringEvent
from meridian.storage.db import SessionLocal
from meridian.storage.models import EventTable, AssessmentTable, NotificationTable, ConversationTable

logger = logging.getLogger("meridian.storage.repository")

SEVERITY_RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}


def save_engineering_event(event: EngineeringEvent, db: Optional[Session] = None) -> EventTable:
    """Save normalized EngineeringEvent into database."""
    session = db or SessionLocal()
    should_close = db is None

    try:
        existing = (
            session.query(EventTable)
            .filter(
                EventTable.repository == event.repository,
                EventTable.pr_number == event.pr_number,
                EventTable.head_sha == event.head_sha,
                EventTable.action == event.action,
            )
            .order_by(EventTable.id.desc())
            .first()
        )
        if existing:
            logger.info(f"EngineeringEvent already exists id={existing.id} for {event.key}")
            return existing

        db_event = EventTable(
            repository=event.repository,
            github_event_type=event.event_type,
            action=event.action,
            pr_number=event.pr_number,
            head_sha=event.head_sha,
            base_sha=event.base_sha,
            title=event.title,
            body=event.body or "",
            author=event.author,
            url=event.url,
            ci_status=event.ci_status,
        )
        db_event.changed_files = event.changed_files

        session.add(db_event)
        session.commit()
        session.refresh(db_event)
        logger.info(f"Persisted EventTable id={db_event.id} for {event.key}")
        return db_event
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to save EngineeringEvent: {e}")
        raise
    finally:
        if should_close:
            session.close()


def get_event_by_pr(repository: str, pr_number: int, db: Optional[Session] = None) -> Optional[EventTable]:
    """Fetch the latest EngineeringEvent record for a given repository and PR number."""
    session = db or SessionLocal()
    should_close = db is None
    try:
        return (
            session.query(EventTable)
            .options(joinedload(EventTable.assessments))
            .filter(EventTable.repository == repository, EventTable.pr_number == pr_number)
            .order_by(EventTable.id.desc())
            .first()
        )
    finally:
        if should_close:
            session.close()


def save_risk_assessment(
    event_id: int,
    severity: str,
    summary: str,
    reason: str,
    affected_areas: List[str],
    recommended_action: str,
    confidence: float = 1.0,
    ai_status: str = "success",
    db: Optional[Session] = None,
) -> AssessmentTable:
    """Save risk assessment record."""
    session = db or SessionLocal()
    should_close = db is None

    try:
        assessment = AssessmentTable(
            event_id=event_id,
            severity=severity.upper(),
            summary=summary,
            reason=reason,
            recommended_action=recommended_action,
            confidence=confidence,
            ai_status=ai_status,
        )
        assessment.affected_areas = affected_areas

        session.add(assessment)
        session.commit()
        session.refresh(assessment)
        logger.info(f"Persisted AssessmentTable id={assessment.id} severity={severity} for event_id={event_id}")
        return assessment
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to save AssessmentTable: {e}")
        raise
    finally:
        if should_close:
            session.close()


def get_assessment_for_pr(repository: str, pr_number: int, db: Optional[Session] = None) -> Optional[AssessmentTable]:
    """Fetch latest risk assessment for a repository and PR number."""
    session = db or SessionLocal()
    should_close = db is None
    try:
        return (
            session.query(AssessmentTable)
            .options(joinedload(AssessmentTable.event))
            .join(EventTable, AssessmentTable.event_id == EventTable.id)
            .filter(EventTable.repository == repository, EventTable.pr_number == pr_number)
            .order_by(AssessmentTable.id.desc())
            .first()
        )
    finally:
        if should_close:
            session.close()


def get_recent_assessments(
    hours: int = 24,
    min_severity: str = "MEDIUM",
    db: Optional[Session] = None,
) -> List[AssessmentTable]:
    """Fetch recent assessments created within the last N hours with severity >= min_severity."""
    session = db or SessionLocal()
    should_close = db is None
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        min_rank = SEVERITY_RANK.get(min_severity.upper(), 2)

        assessments = (
            session.query(AssessmentTable)
            .options(joinedload(AssessmentTable.event))
            .filter(AssessmentTable.created_at >= cutoff)
            .order_by(AssessmentTable.id.desc())
            .all()
        )

        return [a for a in assessments if SEVERITY_RANK.get(a.severity, 0) >= min_rank]
    finally:
        if should_close:
            session.close()


def is_notification_duplicate(dedup_key: str, db: Optional[Session] = None) -> bool:
    """Check if a notification with dedup_key was already sent."""
    session = db or SessionLocal()
    should_close = db is None
    try:
        existing = session.query(NotificationTable).filter(NotificationTable.dedup_key == dedup_key).first()
        return existing is not None
    finally:
        if should_close:
            session.close()


def record_notification(
    assessment_id: int,
    channel: str,
    conversation_id: str,
    dedup_key: str,
    status: str = "sent",
    db: Optional[Session] = None,
) -> NotificationTable:
    """Record a sent notification in database."""
    session = db or SessionLocal()
    should_close = db is None
    try:
        notification = NotificationTable(
            assessment_id=assessment_id,
            channel=channel,
            conversation_id=conversation_id,
            dedup_key=dedup_key,
            status=status,
        )
        session.add(notification)
        session.commit()
        session.refresh(notification)
        return notification
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to record notification: {e}")
        raise
    finally:
        if should_close:
            session.close()


def register_active_conversation(
    channel: str,
    conversation_id: str,
    connection_id: Optional[str] = None,
    db: Optional[Session] = None,
) -> ConversationTable:
    """Register or update active Caspian conversation for channel routing."""
    session = db or SessionLocal()
    should_close = db is None
    try:
        conv = (
            session.query(ConversationTable)
            .filter(ConversationTable.conversation_id == conversation_id)
            .first()
        )
        if not conv:
            conv = ConversationTable(
                channel=channel,
                conversation_id=conversation_id,
                connection_id=connection_id,
            )
            session.add(conv)
        else:
            conv.last_active_at = datetime.now(timezone.utc)
            if connection_id:
                conv.connection_id = connection_id

        session.commit()
        session.refresh(conv)
        return conv
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to register active conversation: {e}")
        raise
    finally:
        if should_close:
            session.close()


def get_active_conversations(
    channel: Optional[str] = None,
    db: Optional[Session] = None,
) -> List[ConversationTable]:
    """Fetch active conversations filtered by channel if provided."""
    session = db or SessionLocal()
    should_close = db is None
    try:
        query = session.query(ConversationTable)
        if channel:
            query = query.filter(ConversationTable.channel == channel)
        return query.order_by(ConversationTable.last_active_at.desc()).all()
    finally:
        if should_close:
            session.close()
