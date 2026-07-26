import fnmatch
from typing import List, Sequence
from meridian.config import settings
from meridian.analysis.models import PathClassification


def match_glob_pattern(filepath: str, pattern: str) -> bool:
    """Check if a filepath matches a glob pattern like 'src/auth/**' or '*.yml'."""
    filepath = filepath.replace("\\", "/")
    pattern = pattern.replace("\\", "/")

    if fnmatch.fnmatch(filepath, pattern):
        return True

    # Handle double asterisk '**' wildcard patterns
    if "**" in pattern:
        # e.g., 'src/auth/**' -> match anything starting with 'src/auth/'
        prefix = pattern.split("**")[0]
        if prefix and filepath.startswith(prefix):
            return True

    return False


def classify_paths(
    file_list: Sequence[str],
    sensitive_patterns: Sequence[str] = None,
) -> PathClassification:
    """Classify a list of changed files against configured sensitive path patterns."""
    patterns = sensitive_patterns if sensitive_patterns is not None else settings.sensitive_paths
    matched_files = []
    matched_patterns_set = set()

    for filepath in file_list:
        for pattern in patterns:
            if match_glob_pattern(filepath, pattern):
                matched_files.append(filepath)
                matched_patterns_set.add(pattern)
                break  # Matched at least one sensitive pattern

    return PathClassification(
        is_sensitive=len(matched_files) > 0,
        matched_files=matched_files,
        matched_patterns=sorted(list(matched_patterns_set)),
    )
