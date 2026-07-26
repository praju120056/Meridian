from datetime import datetime, timezone
from typing import List, Optional
from pydantic import BaseModel, Field


class PRFileChange(BaseModel):
    filename: str
    status: str  # added, modified, removed, renamed
    additions: int = 0
    deletions: int = 0
    changes: int = 0
    patch: Optional[str] = None


class EngineeringEvent(BaseModel):
    """Normalized engineering event representation inside Meridian."""

    event_type: str = "pull_request"
    action: str  # opened, synchronize, reopened, etc.
    repository: str  # owner/repo e.g. praju120056/meridian-demo
    pr_number: int
    head_sha: str
    base_sha: str
    title: str
    body: Optional[str] = ""
    author: str
    url: str
    changed_files: List[str] = Field(default_factory=list)
    file_changes: List[PRFileChange] = Field(default_factory=list)
    ci_status: str = "unknown"  # success, failure, pending, unknown
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def key(self) -> str:
        """Deduplication key for this PR state."""
        return f"{self.repository}#PR{self.pr_number}@{self.head_sha[:7]}"
