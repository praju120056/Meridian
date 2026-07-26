import logging
from typing import List, Optional
from sqlalchemy.orm import Session
from caspian_sdk import blocks
from meridian.github.models import EngineeringEvent
from meridian.storage.models import AssessmentTable
from meridian.storage.repository import (
    is_notification_duplicate,
    record_notification,
    get_active_conversations,
)

logger = logging.getLogger("meridian.communication.routing")


def build_alert_blocks(event: EngineeringEvent, assessment: AssessmentTable) -> List[dict]:
    """Build provider-neutral Caspian blocks for PR alerts."""
    header_text = f"PR #{event.pr_number} — {assessment.severity}"
    summary_text = f"*{event.title}*"

    fields_items = [
        {"title": "Repository", "value": event.repository},
        {"title": "Author", "value": event.author},
        {"title": "Why this matters", "value": assessment.reason},
        {"title": "Affected areas", "value": ", ".join(assessment.affected_areas) or "general"},
        {"title": "Recommended action", "value": assessment.recommended_action},
    ]

    if event.ci_status:
        fields_items.append({"title": "CI Status", "value": event.ci_status.upper()})

    res_blocks = [
        blocks.heading(header_text),
        blocks.text(summary_text),
        blocks.divider(),
        blocks.fields(fields_items),
        blocks.divider(),
        blocks.buttons([
            {"label": "View PR on GitHub", "url": event.url}
        ])
    ]

    return res_blocks


def build_telegram_text(event: EngineeringEvent, assessment: AssessmentTable) -> str:
    """Build short urgent text for Telegram notifications."""
    return (
        f"🚨 PR #{event.pr_number} ({assessment.severity}): {event.title}\n"
        f"Why: {assessment.reason}\n"
        f"Affected: {', '.join(assessment.affected_areas)}\n"
        f"Action: {assessment.recommended_action}\n"
        f"Link: {event.url}"
    )


def dispatch_proactive_alert(
    event: EngineeringEvent,
    assessment: AssessmentTable,
    caspian_client=None,
    db: Optional[Session] = None,
) -> List[str]:
    """Dispatch proactive alerts based on severity policy:

    - LOW: Store only (returns empty list of sent channels)
    - MEDIUM: Dispatch to active Slack conversation(s)
    - HIGH: Dispatch to active Slack and Telegram conversation(s)
    """
    severity = assessment.severity.upper()
    sent_channels = []

    if severity == "LOW":
        logger.info(f"Proactive routing: {event.key} is LOW severity. Persisted only.")
        return []

    target_channels = ["slack"]
    if severity == "HIGH":
        target_channels.append("telegram")

    for channel in target_channels:
        dedup_key = f"{event.repository}#PR{event.pr_number}@{event.head_sha[:7]}:{channel}:{severity}"

        if is_notification_duplicate(dedup_key, db=db):
            logger.info(f"Skipping duplicate alert for key: {dedup_key}")
            continue

        active_convs = get_active_conversations(channel=channel, db=db)

        if not active_convs:
            logger.warning(f"No active Caspian conversation found for channel '{channel}' to send alert {dedup_key}")
            continue

        for conv in active_convs:
            try:
                if caspian_client:
                    if channel == "telegram":
                        text_msg = build_telegram_text(event, assessment)
                        caspian_client.send_message(conv.conversation_id, text=text_msg)
                    else:
                        alert_blocks = build_alert_blocks(event, assessment)
                        fallback_text = f"PR #{event.pr_number} [{severity}] - {event.title}"
                        caspian_client.send_message(conv.conversation_id, text=fallback_text, blocks=alert_blocks)

                record_notification(
                    assessment_id=assessment.id,
                    channel=channel,
                    conversation_id=conv.conversation_id,
                    dedup_key=dedup_key,
                    status="sent",
                    db=db,
                )
                logger.info(f"Sent proactive alert to {channel} (conv: {conv.conversation_id}) for {event.key}")
                sent_channels.append(channel)
            except Exception as e:
                logger.error(f"Failed to send proactive alert to {channel}: {e}")
                record_notification(
                    assessment_id=assessment.id,
                    channel=channel,
                    conversation_id=conv.conversation_id,
                    dedup_key=dedup_key,
                    status="failed",
                    db=db,
                )

    return sent_channels
