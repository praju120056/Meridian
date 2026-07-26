from typing import List
from meridian.github.models import EngineeringEvent

PR_ANALYSIS_SYSTEM_PROMPT = """You are Meridian, a senior AI engineering-awareness agent.
Your task is to analyze GitHub pull requests and evaluate their engineering significance and risk.

Guidelines:
1. Focus on actual engineering impact: security changes, authentication, infrastructure/workflow changes, API contracts, breaking changes, or failing CI.
2. Be concise and precise. Avoid generic fluff.
3. Choose severity_candidate carefully:
   - LOW: routine docs, minor typos, isolated non-sensitive UI/utility changes.
   - MEDIUM: meaningful application behavior changes, moderate surface area, workflow files.
   - HIGH: authentication/security logic changes, dangerous token modifications, or critical architectural alterations with active failures.
4. Output MUST strictly match the requested JSON schema.
"""


def build_pr_analysis_prompt(event: EngineeringEvent, file_changes_summary: List[str]) -> str:
    files_str = "\n".join(f"- {f}" for f in file_changes_summary[:30])
    if len(file_changes_summary) > 30:
        files_str += f"\n... and {len(file_changes_summary) - 30} more files"

    prompt = f"""Analyze the following GitHub Pull Request:

Repository: {event.repository}
PR #{event.pr_number}: {event.title}
Author: {event.author}
Action: {event.action}
Current CI Status: {event.ci_status}
PR Description:
{event.body or "(No description provided)"}

Changed Files ({len(event.changed_files)} total):
{files_str or "(No file details)"}

Provide a structured risk assessment focusing on security impact, component risk, and recommended reviewer action.
"""
    return prompt
