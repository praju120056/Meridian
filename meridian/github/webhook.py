import logging
from typing import Dict, Any
from fastapi import APIRouter, Request, HTTPException, Header, status
from meridian.config import settings
from meridian.github.security import verify_github_signature
from meridian.github.parser import parse_pull_request_event
from meridian.github.client import GitHubClient
from meridian.github.models import EngineeringEvent
from meridian.storage.repository import save_engineering_event
from meridian.analysis.pipeline import analyze_pull_request
from meridian.communication.caspian import get_caspian_manager
from meridian.communication.routing import dispatch_proactive_alert

logger = logging.getLogger("meridian.github.webhook")

router = APIRouter(prefix="/github", tags=["github"])


@router.post("/webhook")
async def handle_github_webhook(
    request: Request,
    x_github_event: str = Header(default="pull_request"),
    x_hub_signature_256: str = Header(default=""),
):
    """GitHub Webhook Receiver Endpoint."""
    payload_bytes = await request.body()

    # 1. Signature Verification (if secret configured)
    if settings.github_webhook_secret and settings.github_webhook_secret != "ignore":
        if not verify_github_signature(payload_bytes, x_hub_signature_256, settings.github_webhook_secret):
            logger.warning("Rejected GitHub webhook: Invalid signature")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid GitHub webhook signature",
            )

    # Parse JSON body
    try:
        payload = await request.json()
    except Exception as e:
        logger.error(f"Failed to parse webhook JSON payload: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload")

    # 2. Ignore non-pull_request events safely
    if x_github_event != "pull_request":
        logger.info(f"Ignored non-PR event: {x_github_event}")
        return {"status": "ignored", "reason": f"Unsupported event: {x_github_event}"}

    # 3. Parse PR payload into EngineeringEvent
    event: EngineeringEvent = parse_pull_request_event(payload, event_name=x_github_event)
    if not event:
        return {"status": "ignored", "reason": "PR action not tracked"}

    # 4. Enrich with PR files and CI status from GitHub API
    gh_client = GitHubClient()
    file_changes = gh_client.get_pr_files(event.repository, event.pr_number)
    event.file_changes = file_changes
    event.changed_files = [f.filename for f in file_changes]
    event.ci_status = gh_client.get_ci_status(event.repository, event.head_sha)

    # 5. Persist event in SQLite DB
    db_event = save_engineering_event(event)

    # 6. Run Analysis Pipeline (Deterministic + LLM)
    assessment, det_result = analyze_pull_request(event, db_event.id)

    # 7. Dispatch Proactive Alerts via Caspian
    mgr = get_caspian_manager()
    caspian_client = mgr.client if mgr else None
    sent_channels = dispatch_proactive_alert(event, assessment, caspian_client=caspian_client)

    logger.info(
        f"Processed Webhook: {event.key} | Severity: {assessment.severity} "
        f"| Alerted Channels: {sent_channels}"
    )

    return {
        "status": "processed",
        "event_id": db_event.id,
        "assessment_id": assessment.id,
        "event_key": event.key,
        "repository": event.repository,
        "pr_number": event.pr_number,
        "severity": assessment.severity,
        "summary": assessment.summary,
        "ai_status": assessment.ai_status,
        "alerted_channels": sent_channels,
        "changed_files_count": len(event.changed_files),
        "ci_status": event.ci_status,
    }
