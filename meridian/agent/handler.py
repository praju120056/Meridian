import re
import logging
from typing import Optional
from caspian_sdk import Message, blocks
from meridian.agent.tools import get_pr_assessment_tool, get_important_today_tool

logger = logging.getLogger("meridian.agent.handler")


def extract_pr_number(text: str) -> Optional[int]:
    """Extract PR number from message text (e.g. 'PR #12', 'PR 12', '#12')."""
    match = re.search(r"(?:pr|pull\s*request)?\s*#?\b(\d+)\b", text, re.IGNORECASE)
    if match:
        try:
            return int(match.group(1))
        except ValueError:
            return None
    return None


def handle_conversational_message(message: Message, db=None):
    """Process incoming Caspian developer message and reply with requested engineering insights."""
    raw_text = (message.text or "").strip()
    text_lower = raw_text.lower()

    logger.info(f"Agent handling message from {message.sender}: '{raw_text}' on {message.channel}")

    # Intent 1: WHY_FLAGGED ("Why did you flag PR #12?", "Why is PR 12 flagged?")
    if "why" in text_lower or "flag" in text_lower or "reason" in text_lower:
        pr_number = extract_pr_number(raw_text)
        if pr_number is not None:
            assessment = get_pr_assessment_tool(pr_number, db=db)
            if assessment:
                reply_text = (
                    f"I flagged **PR #{pr_number}** ({assessment['title']}) as **{assessment['severity']}** severity.\n\n"
                    f"**Why this matters:** {assessment['reason']}\n"
                    f"**Affected areas:** {', '.join(assessment['affected_areas']) or 'general'}\n"
                    f"**CI Status:** {assessment['ci_status'].upper()}\n"
                    f"**Recommended action:** {assessment['recommended_action']}\n\n"
                    f"[View PR on GitHub]({assessment['url']})"
                )
                message.reply(reply_text)
                return
            else:
                message.reply(
                    f"I don't have a record for **PR #{pr_number}** yet. "
                    "Make sure the pull request has been opened or synchronized on the repository."
                )
                return

    # Intent 2: IMPORTANT_TODAY ("Anything important today?", "What needs attention?")
    if any(k in text_lower for k in ["important", "today", "attention", "urgent", "highlights", "summary"]):
        items = get_important_today_tool(hours=24, min_severity="MEDIUM", db=db)
        if not items:
            message.reply(
                "No **MEDIUM** or **HIGH** severity PR events were flagged in the last 24 hours. "
                "Everything looks quiet!"
            )
            return

        lines = [f"Here are the important engineering events from today ({len(items)} items):\n"]
        for idx, item in enumerate(items, 1):
            lines.append(
                f"{idx}. **PR #{item['pr_number']} — {item['severity']}**: {item['title']}\n"
                f"   - **Why:** {item['reason']}\n"
                f"   - **Action:** {item['recommended_action']}\n"
                f"   - [View PR]({item['url']})"
            )

        message.reply("\n\n".join(lines))
        return

    # Intent 3: Ping
    if text_lower == "ping":
        message.reply("pong")
        return

    # Intent 4: Fallback
    fallback_msg = (
        "I am **Meridian**, your AI engineering-awareness agent watching GitHub PRs.\n\n"
        "You can ask me questions such as:\n"
        "• *'Why did you flag PR #12?'*\n"
        "• *'Anything important today?'*\n"
        "• *'What needs attention?'*"
    )
    message.reply(fallback_msg)
