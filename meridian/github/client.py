import logging
from typing import List, Dict, Any, Optional
import httpx
from meridian.config import settings
from meridian.github.models import PRFileChange

logger = logging.getLogger("meridian.github.client")


class GitHubClient:
    """Client for interacting with GitHub REST API."""

    def __init__(self, token: Optional[str] = None):
        self.token = token or settings.github_token
        self.base_url = "https://api.github.com"

    def _headers(self) -> Dict[str, str]:
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "Meridian-Agent",
        }
        if self.token:
            headers["Authorization"] = f"token {self.token}"
        return headers

    def get_pr_files(self, repository: str, pr_number: int) -> List[PRFileChange]:
        """Fetch list of changed files for a pull request."""
        url = f"{self.base_url}/repos/{repository}/pulls/{pr_number}/files"
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(url, headers=self._headers())
                if resp.status_code == 200:
                    files_data = resp.json()
                    results = []
                    for f in files_data:
                        results.append(
                            PRFileChange(
                                filename=f.get("filename", ""),
                                status=f.get("status", "modified"),
                                additions=f.get("additions", 0),
                                deletions=f.get("deletions", 0),
                                changes=f.get("changes", 0),
                                patch=f.get("patch"),
                            )
                        )
                    return results
                else:
                    logger.warning(f"GitHub API error fetching PR files ({resp.status_code}): {resp.text}")
                    return []
        except Exception as e:
            logger.error(f"Failed to fetch PR files for {repository}#{pr_number}: {e}")
            return []

    def get_ci_status(self, repository: str, ref: str) -> str:
        """Fetch combined CI status and check runs for a commit ref.

        Returns: 'success', 'failure', 'pending', or 'unknown'.
        """
        if not ref:
            return "unknown"

        url_status = f"{self.base_url}/repos/{repository}/commits/{ref}/status"
        url_checks = f"{self.base_url}/repos/{repository}/commits/{ref}/check-runs"

        try:
            with httpx.Client(timeout=10.0) as client:
                # 1. Combined Status API
                resp_status = client.get(url_status, headers=self._headers())
                combined_state = "unknown"
                if resp_status.status_code == 200:
                    combined_state = resp_status.json().get("state", "unknown")

                # 2. Check Runs API
                resp_checks = client.get(url_checks, headers=self._headers())
                check_conclusions = []
                if resp_checks.status_code == 200:
                    check_runs = resp_checks.json().get("check_runs", [])
                    for cr in check_runs:
                        conc = cr.get("conclusion") or cr.get("status")
                        if conc:
                            check_conclusions.append(conc)

                # Determine final status
                if combined_state == "failure" or "failure" in check_conclusions or "action_required" in check_conclusions:
                    return "failure"
                if combined_state == "pending" or "in_progress" in check_conclusions:
                    return "pending"
                if combined_state == "success" or (check_conclusions and all(c == "success" for c in check_conclusions)):
                    return "success"

                return combined_state
        except Exception as e:
            logger.error(f"Failed to fetch CI status for {repository}@{ref[:7]}: {e}")
            return "unknown"
