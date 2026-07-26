from typing import List
from pydantic import BaseModel, Field


class PathClassification(BaseModel):
    is_sensitive: bool = False
    matched_files: List[str] = Field(default_factory=list)
    matched_patterns: List[str] = Field(default_factory=list)


class DeterministicSignals(BaseModel):
    has_sensitive_paths: bool = False
    ci_failed: bool = False
    is_large_pr: bool = False
    has_workflow_changes: bool = False
    sensitive_files: List[str] = Field(default_factory=list)
    total_files_changed: int = 0


class DeterministicPolicyResult(BaseModel):
    severity: str  # LOW, MEDIUM, HIGH
    signals: DeterministicSignals
    reason: str
