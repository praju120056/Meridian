import hmac
import hashlib
import os
import pytest
from fastapi.testclient import TestClient
from meridian.main import app
from meridian.config import settings
from meridian.storage.db import init_db


@pytest.fixture(autouse=True)
def setup_test_db():
    init_db()


def compute_signature(payload_bytes: bytes, secret: str) -> str:
    mac = hmac.new(secret.encode("utf-8"), msg=payload_bytes, digestmod=hashlib.sha256)
    return f"sha256={mac.hexdigest()}"


def load_fixture_bytes(filename: str) -> bytes:
    path = os.path.join(os.path.dirname(__file__), "fixtures", filename)
    with open(path, "rb") as f:
        return f.read()


def test_valid_webhook_signature_accepted():
    payload_bytes = load_fixture_bytes("github_pr_opened.json")
    secret = settings.github_webhook_secret
    sig = compute_signature(payload_bytes, secret)

    with TestClient(app) as client:
        response = client.post(
            "/github/webhook",
            content=payload_bytes,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-Hub-Signature-256": sig,
                "Content-Type": "application/json",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "processed"
        assert data["pr_number"] == 12


def test_invalid_webhook_signature_rejected():
    payload_bytes = load_fixture_bytes("github_pr_opened.json")
    bad_sig = "sha256=invalid1234567890123456789012345678901234567890123456789012345678"

    with TestClient(app) as client:
        response = client.post(
            "/github/webhook",
            content=payload_bytes,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-Hub-Signature-256": bad_sig,
                "Content-Type": "application/json",
            },
        )

        assert response.status_code == 401
        assert "Invalid GitHub webhook signature" in response.json()["detail"]


def test_unsupported_event_type_ignored():
    payload_bytes = load_fixture_bytes("github_pr_opened.json")
    secret = settings.github_webhook_secret
    sig = compute_signature(payload_bytes, secret)

    with TestClient(app) as client:
        response = client.post(
            "/github/webhook",
            content=payload_bytes,
            headers={
                "X-GitHub-Event": "issues",
                "X-Hub-Signature-256": sig,
                "Content-Type": "application/json",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ignored"
