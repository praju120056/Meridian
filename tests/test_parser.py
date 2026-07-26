import json
import os
from meridian.github.parser import parse_pull_request_event
from meridian.github.models import EngineeringEvent


def load_fixture(filename: str) -> dict:
    path = os.path.join(os.path.dirname(__file__), "fixtures", filename)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def test_parse_pr_opened_fixture():
    payload = load_fixture("github_pr_opened.json")
    event = parse_pull_request_event(payload, event_name="pull_request")

    assert isinstance(event, EngineeringEvent)
    assert event.action == "opened"
    assert event.pr_number == 12
    assert event.repository == "praju120056/meridian-demo"
    assert event.title == "Refactor refresh-token validation"
    assert event.author == "octocat"
    assert event.head_sha == "a1b2c3d4e5f678901234567890abcdef12345678"
    assert event.key == "praju120056/meridian-demo#PR12@a1b2c3d"


def test_parse_pr_sync_fixture():
    payload = load_fixture("github_pr_sync.json")
    event = parse_pull_request_event(payload, event_name="pull_request")

    assert isinstance(event, EngineeringEvent)
    assert event.action == "synchronize"
    assert event.pr_number == 12
    assert event.head_sha == "9999888877776666555544443333222211110000"
    assert event.key == "praju120056/meridian-demo#PR12@9999888"


def test_parse_unsupported_event():
    payload = load_fixture("github_pr_opened.json")
    event = parse_pull_request_event(payload, event_name="issues")
    assert event is None
