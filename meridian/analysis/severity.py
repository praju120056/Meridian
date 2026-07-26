import logging
from typing import Sequence
from meridian.github.models import EngineeringEvent
from meridian.analysis.paths import classify_paths
from meridian.analysis.models import DeterministicSignals, DeterministicPolicyResult

logger = logging.getLogger("meridian.analysis.severity")


def evaluate_deterministic_severity(
    event: EngineeringEvent,
    sensitive_patterns: Sequence[str] = None,
) -> DeterministicPolicyResult:
    """Evaluate deterministic risk signals and compute baseline severity.

    Rules:
    - Sensitive Path AND CI Failure -> HIGH
    - Sensitive Path OR CI Failure -> MEDIUM
    - Large PR (>20 files) OR Workflow/Infra changes -> MEDIUM
    - Otherwise -> LOW
    """
    files = event.changed_files
    path_class = classify_paths(files, sensitive_patterns)

    ci_failed = (event.ci_status or "").lower() == "failure"
    is_large_pr = len(files) > 20
    has_workflow_changes = any(
        f.startswith(".github/workflows/") or f.startswith("infra/") for f in files
    )

    signals = DeterministicSignals(
        has_sensitive_paths=path_class.is_sensitive,
        ci_failed=ci_failed,
        is_large_pr=is_large_pr,
        has_workflow_changes=has_workflow_changes,
        sensitive_files=path_class.matched_files,
        total_files_changed=len(files),
    )

    # 1. HIGH severity: Sensitive path AND CI failing
    if signals.has_sensitive_paths and signals.ci_failed:
        severity = "HIGH"
        reasons = [
            f"Security-sensitive paths modified ({', '.join(signals.sensitive_files)})",
            "CI build is currently failing",
        ]
        reason_str = " AND ".join(reasons)

    # 2. MEDIUM severity: Sensitive path alone, or CI failure alone, or large PR / workflow changes
    elif signals.has_sensitive_paths:
        severity = "MEDIUM"
        reason_str = f"Security-sensitive paths modified ({', '.join(signals.sensitive_files)})"
    elif signals.ci_failed:
        severity = "MEDIUM"
        reason_str = "CI build is currently failing for PR"
    elif signals.has_workflow_changes:
        severity = "MEDIUM"
        reason_str = "CI/Workflow or infrastructure files modified"
    elif signals.is_large_pr:
        severity = "MEDIUM"
        reason_str = f"Large PR affecting {len(files)} files"

    # 3. LOW severity: Routine change
    else:
        severity = "LOW"
        reason_str = "Routine change with passing/unknown CI and non-sensitive paths"

    logger.info(f"Deterministic policy for {event.key}: severity={severity} | reason={reason_str}")

    return DeterministicPolicyResult(
        severity=severity,
        signals=signals,
        reason=reason_str,
    )
