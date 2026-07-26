import logging
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from meridian.config import settings
from meridian.storage.repository import (
    get_assessment_for_pr,
    get_event_by_pr,
    get_recent_assessments,
)

logger = logging.getLogger("meridian.agent.tools")


def get_pr_assessment_tool(
    pr_number: int,
    repository: Optional[str] = None,
    db: Optional[Session] = None,
) -> Optional[Dict[str, Any]]:
    """Retrieve detailed assessment for a given PR number."""
    repo = repository or settings.target_github_repo
    assessment = get_assessment_for_pr(repo, pr_number, db=db)
    if not assessment:
        return None

    event = assessment.event or get_event_by_pr(repo, pr_number, db=db)
    if not event:
        return None

    return {
        "pr_number": pr_number,
        "repository": repo,
        "title": event.title,
        "author": event.author,
        "url": event.url,
        "severity": assessment.severity,
        "summary": assessment.summary,
        "reason": assessment.reason,
        "affected_areas": assessment.affected_areas,
        "recommended_action": assessment.recommended_action,
        "ci_status": event.ci_status,
        "changed_files": event.changed_files,
        "created_at": assessment.created_at.isoformat() if assessment.created_at else "",
    }


def get_important_today_tool(
    hours: int = 24,
    min_severity: str = "MEDIUM",
    db: Optional[Session] = None,
) -> List[Dict[str, Any]]:
    """Retrieve recent assessments matching or exceeding min_severity."""
    assessments = get_recent_assessments(hours=hours, min_severity=min_severity, db=db)
    results = []

    for a in assessments:
        ev = a.event
        if not ev:
            continue
        results.append({
            "pr_number": ev.pr_number,
            "repository": ev.repository,
            "title": ev.title,
            "severity": a.severity,
            "summary": a.summary,
            "reason": a.reason,
            "affected_areas": a.affected_areas,
            "recommended_action": a.recommended_action,
            "url": ev.url,
        })

    return results
