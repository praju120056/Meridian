from meridian.analysis.paths import classify_paths, match_glob_pattern


def test_match_glob_pattern():
    assert match_glob_pattern("src/auth/session.py", "src/auth/**")
    assert match_glob_pattern("src/auth/login.py", "src/auth/**")
    assert match_glob_pattern(".github/workflows/ci.yml", ".github/workflows/**")
    assert match_glob_pattern("infra/terraform/main.tf", "infra/**")
    assert match_glob_pattern("migrations/0001_init.sql", "migrations/**")

    assert not match_glob_pattern("src/utils/helpers.py", "src/auth/**")
    assert not match_glob_pattern("docs/index.md", "src/auth/**")


def test_classify_paths_sensitive():
    files = ["src/auth/session.py", "docs/README.md"]
    patterns = ["src/auth/**", "infra/**"]

    res = classify_paths(files, patterns)
    assert res.is_sensitive is True
    assert res.matched_files == ["src/auth/session.py"]
    assert res.matched_patterns == ["src/auth/**"]


def test_classify_paths_non_sensitive():
    files = ["src/utils/math.py", "docs/README.md"]
    patterns = ["src/auth/**", "infra/**"]

    res = classify_paths(files, patterns)
    assert res.is_sensitive is False
    assert res.matched_files == []
    assert res.matched_patterns == []
