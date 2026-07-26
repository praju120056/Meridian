import logging
from typing import Tuple, Optional
from sqlalchemy.orm import Session
from meridian.github.models import EngineeringEvent
from meridian.analysis.severity import evaluate_deterministic_severity
from meridian.analysis.models import DeterministicPolicyResult
from meridian.llm.client import GeminiLLMClient, LLMRiskAssessmentSchema
from meridian.storage.models import AssessmentTable
from meridian.storage.repository import save_risk_assessment

logger = logging.getLogger("meridian.analysis.pipeline")

SEVERITY_ORDER = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}


def resolve_final_severity(det_severity: str, llm_severity: Optional[str]) -> str:
    """Resolve final severity by taking the maximum of deterministic and LLM severity."""
    det_rank = SEVERITY_ORDER.get(det_severity.upper(), 1)
    llm_rank = SEVERITY_ORDER.get((llm_severity or "").upper(), 1)
    final_rank = max(det_rank, llm_rank)

    for sev, rank in SEVERITY_ORDER.items():
        if rank == final_rank:
            return sev
    return "MEDIUM"


def analyze_pull_request(
    event: EngineeringEvent,
    db_event_id: int,
    llm_client: Optional[GeminiLLMClient] = None,
    db: Optional[Session] = None,
) -> Tuple[AssessmentTable, DeterministicPolicyResult]:
    """Run full Meridian analysis pipeline on an EngineeringEvent.

    1. Idempotency check (reuse existing assessment if same event/head_sha)
    2. Deterministic signal classification
    3. LLM semantic assessment (if available)
    4. Final severity resolution
    5. Database persistence
    """
    logger.info(f"Starting Meridian analysis pipeline for {event.key}...")

    # Idempotency Check: Return existing assessment if already evaluated for this commit head_sha
    from meridian.storage.repository import get_assessment_for_pr
    existing_assessment = get_assessment_for_pr(event.repository, event.pr_number, db=db)
    if existing_assessment and existing_assessment.event and existing_assessment.event.head_sha == event.head_sha:
        logger.info(
            f"Risk assessment already exists id={existing_assessment.id} for {event.key} (head_sha={event.head_sha}). "
            "Reusing existing assessment for idempotency."
        )
        det_result: DeterministicPolicyResult = evaluate_deterministic_severity(event)
        return existing_assessment, det_result

    # Step 1: Deterministic Analysis
    det_result: DeterministicPolicyResult = evaluate_deterministic_severity(event)

    # Step 2: LLM Semantic Assessment
    client = llm_client or GeminiLLMClient()
    llm_assessment: Optional[LLMRiskAssessmentSchema] = client.analyze_pr(event)

    # Step 3: Combine & Resolve Final Severity
    if llm_assessment:
        final_severity = resolve_final_severity(
            det_result.severity, llm_assessment.severity_candidate
        )
        summary = llm_assessment.summary
        reason = f"{det_result.reason} | Semantic LLM Assessment: {llm_assessment.reason}"
        affected_areas = llm_assessment.affected_areas or (
            det_result.signals.sensitive_files if det_result.signals.has_sensitive_paths else ["general"]
        )
        recommended_action = llm_assessment.recommended_action
        confidence = llm_assessment.confidence
        ai_status = "success"
    else:
        logger.info(f"Using conservative deterministic fallback for {event.key}")
        final_severity = det_result.severity
        summary = f"PR #{event.pr_number}: {event.title} ({event.action})"
        reason = det_result.reason
        affected_areas = (
            det_result.signals.sensitive_files if det_result.signals.has_sensitive_paths else ["general"]
        )
        recommended_action = "Review before merge" if final_severity in ("MEDIUM", "HIGH") else "Standard code review"
        confidence = 1.0
        ai_status = "failed_fallback"

    # Step 4: Persist Assessment Record
    assessment_record = save_risk_assessment(
        event_id=db_event_id,
        severity=final_severity,
        summary=summary,
        reason=reason,
        affected_areas=affected_areas,
        recommended_action=recommended_action,
        confidence=confidence,
        ai_status=ai_status,
        db=db,
    )

    logger.info(
        f"Pipeline complete for {event.key}: final_severity={final_severity} "
        f"[AI status={ai_status}] (Assessment ID={assessment_record.id})"
    )

    return assessment_record, det_result
