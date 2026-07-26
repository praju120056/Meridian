import pytest
from meridian.github.models import EngineeringEvent
from meridian.analysis.severity import evaluate_deterministic_severity


def create_test_event(
    changed_files: list[str],
    ci_status: str = "success",
) -> EngineeringEvent:
    return EngineeringEvent(
        action="opened",
        repository="praju120056/meridian-demo",
        pr_number=12,
        head_sha="a1b2c3d4",
        base_sha="12345678",
        title="Test PR",
        author="alice",
        url="https://github.com/praju120056/meridian-demo/pull/12",
        changed_files=changed_files,
        ci_status=ci_status,
    )


@pytest.mark.parametrize(
    "files, ci_status, expected_severity",
    [
        # Routine PR
        (["docs/README.md", "src/utils.py"], "success", "LOW"),
        (["src/ui/Button.tsx"], "unknown", "LOW"),
        # Sensitive path only
        (["src/auth/session.py"], "success", "MEDIUM"),
        # CI failure only
        (["src/utils.py"], "failure", "MEDIUM"),
        # Workflow file modified
        ([".github/workflows/deploy.yml"], "success", "MEDIUM"),
        # Large PR
        ([f"src/file_{i}.py" for i in range(25)], "success", "MEDIUM"),
        # Sensitive path AND CI failure -> HIGH
        (["src/auth/session.py"], "failure", "HIGH"),
    ],
)
def test_evaluate_deterministic_severity_matrix(files, ci_status, expected_severity):
    event = create_test_event(changed_files=files, ci_status=ci_status)
    result = evaluate_deterministic_severity(event, sensitive_patterns=["src/auth/**"])

    assert result.severity == expected_severity
    if expected_severity == "HIGH":
        assert result.signals.has_sensitive_paths is True
        assert result.signals.ci_failed is True
