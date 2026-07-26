import logging
from typing import Optional, Dict, Any
from meridian.github.models import EngineeringEvent

logger = logging.getLogger("meridian.github.parser")


def parse_pull_request_event(payload: Dict[str, Any], event_name: str = "pull_request") -> Optional[EngineeringEvent]:
    """Parse raw GitHub pull_request webhook payload into normalized EngineeringEvent.

    Returns None if event is not a supported pull_request action.
    """
    if event_name != "pull_request":
        logger.info(f"Ignoring non-pull_request GitHub event: {event_name}")
        return None

    action = payload.get("action")
    if action not in ("opened", "synchronize", "reopened", "edited"):
        logger.info(f"Ignoring unhandled PR action: {action}")
        return None

    pr_data = payload.get("pull_request")
    if not pr_data:
        logger.error("Payload missing 'pull_request' object")
        return None

    repo_data = payload.get("repository", {})
    full_name = repo_data.get("full_name") or "unknown/repo"

    head = pr_data.get("head", {})
    base = pr_data.get("base", {})
    user = pr_data.get("user", {})

    event = EngineeringEvent(
        event_type="pull_request",
        action=action,
        repository=full_name,
        pr_number=pr_data.get("number", 0),
        head_sha=head.get("sha", ""),
        base_sha=base.get("sha", ""),
        title=pr_data.get("title", ""),
        body=pr_data.get("body", "") or "",
        author=user.get("login", "unknown"),
        url=pr_data.get("html_url", ""),
    )

    logger.info(
        f"Parsed EngineeringEvent: {event.repository}#PR{event.pr_number} "
        f"[{event.action}] by {event.author} ({event.head_sha[:7]})"
    )
    return event
