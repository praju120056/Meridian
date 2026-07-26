import json
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from meridian.storage.db import Base


def utc_now():
    return datetime.now(timezone.utc)


class EventTable(Base):
    __tablename__ = "engineering_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    repository = Column(String, index=True, nullable=False)
    github_event_type = Column(String, default="pull_request")
    action = Column(String, nullable=False)
    pr_number = Column(Integer, index=True, nullable=False)
    head_sha = Column(String, index=True, nullable=False)
    base_sha = Column(String, nullable=False)
    title = Column(String, nullable=False)
    body = Column(Text, default="")
    author = Column(String, nullable=False)
    url = Column(String, nullable=False)
    changed_files_json = Column(Text, default="[]")
    ci_status = Column(String, default="unknown")
    created_at = Column(DateTime, default=utc_now, index=True)

    assessments = relationship("AssessmentTable", back_populates="event", cascade="all, delete-orphan")

    @property
    def changed_files(self) -> list[str]:
        try:
            return json.loads(self.changed_files_json or "[]")
        except Exception:
            return []

    @changed_files.setter
    def changed_files(self, value: list[str]):
        self.changed_files_json = json.dumps(value or [])


class AssessmentTable(Base):
    __tablename__ = "risk_assessments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(Integer, ForeignKey("engineering_events.id"), nullable=False, index=True)
    severity = Column(String, nullable=False, index=True)  # LOW, MEDIUM, HIGH
    summary = Column(Text, nullable=False)
    reason = Column(Text, nullable=False)
    affected_areas_json = Column(Text, default="[]")
    recommended_action = Column(Text, nullable=False)
    confidence = Column(Float, default=1.0)
    ai_status = Column(String, default="success")  # success, failed_fallback
    created_at = Column(DateTime, default=utc_now, index=True)

    event = relationship("EventTable", back_populates="assessments")
    notifications = relationship("NotificationTable", back_populates="assessment", cascade="all, delete-orphan")

    @property
    def affected_areas(self) -> list[str]:
        try:
            return json.loads(self.affected_areas_json or "[]")
        except Exception:
            return []

    @affected_areas.setter
    def affected_areas(self, value: list[str]):
        self.affected_areas_json = json.dumps(value or [])


class NotificationTable(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    assessment_id = Column(Integer, ForeignKey("risk_assessments.id"), nullable=False, index=True)
    channel = Column(String, nullable=False, index=True)  # slack, telegram
    conversation_id = Column(String, nullable=False)
    dedup_key = Column(String, unique=True, index=True, nullable=False)
    status = Column(String, default="sent")  # sent, failed
    sent_at = Column(DateTime, default=utc_now)

    assessment = relationship("AssessmentTable", back_populates="notifications")


class ConversationTable(Base):
    __tablename__ = "active_conversations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    channel = Column(String, index=True, nullable=False)  # slack, telegram
    conversation_id = Column(String, unique=True, index=True, nullable=False)
    connection_id = Column(String, nullable=True)
    last_active_at = Column(DateTime, default=utc_now)
