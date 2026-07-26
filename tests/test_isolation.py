import os
import sqlite3
import pytest
from meridian.config import settings
import meridian.storage.db
from meridian.github.models import EngineeringEvent
from meridian.storage.repository import (
    save_engineering_event,
    save_risk_assessment,
    get_recent_assessments,
    get_assessment_for_pr,
)
from meridian.agent.tools import get_important_today_tool, get_pr_assessment_tool


def test_pytest_does_not_modify_runtime_database():
    """Regression Test: Verify all tests execute against an isolated in-memory DB and NEVER write to meridian.db on disk."""
    # 1. Assert database_url setting and engine target in-memory SQLite
    assert settings.database_url == "sqlite:///:memory:"
    assert str(meridian.storage.db.engine.url) == "sqlite:///:memory:"

    # 2. Capture initial row count in runtime meridian.db if it exists on disk
    runtime_db_path = os.path.join(os.getcwd(), "meridian.db")
    initial_event_count = 0
    initial_assessment_count = 0

    if os.path.exists(runtime_db_path):
        conn = sqlite3.connect(runtime_db_path)
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM engineering_events")
            initial_event_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM risk_assessments")
            initial_assessment_count = cursor.fetchone()[0]
        except sqlite3.OperationalError:
            pass  # Tables may not exist yet in empty meridian.db
        finally:
            conn.close()

    # 3. Perform implicit db=None repository calls (simulating runtime execution)
    event = EngineeringEvent(
        action="opened",
        repository="praju120056/isolation-test",
        pr_number=999,
        head_sha="deadbeef",
        base_sha="00000000",
        title="Isolation test PR",
        author="testbot",
        url="https://github.com/praju120056/isolation-test/pull/999",
    )

    db_ev = save_engineering_event(event, db=None)
    save_risk_assessment(
        event_id=db_ev.id,
        severity="HIGH",
        summary="Test isolation check",
        reason="Verify DB isolation",
        affected_areas=["test"],
        recommended_action="Pass test",
        db=None,
    )

    # Invoke agent tools with db=None
    important = get_important_today_tool(hours=24, min_severity="LOW", db=None)
    assessment_dict = get_pr_assessment_tool(999, repository="praju120056/isolation-test", db=None)

    assert len(important) >= 1
    assert assessment_dict is not None
    assert assessment_dict["pr_number"] == 999

    # 4. Verify runtime meridian.db on disk was NOT modified at all
    if os.path.exists(runtime_db_path):
        conn = sqlite3.connect(runtime_db_path)
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT COUNT(*) FROM engineering_events")
            final_event_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM risk_assessments")
            final_assessment_count = cursor.fetchone()[0]

            assert final_event_count == initial_event_count, "Runtime meridian.db events count changed during test execution!"
            assert final_assessment_count == initial_assessment_count, "Runtime meridian.db assessments count changed during test execution!"
        except sqlite3.OperationalError:
            pass
        finally:
            conn.close()
