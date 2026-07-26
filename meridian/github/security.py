import hmac
import hashlib
import logging

logger = logging.getLogger("meridian.github.security")


def verify_github_signature(payload_bytes: bytes, signature_header: str, secret: str) -> bool:
    """Verify GitHub webhook payload signature against secret using HMAC SHA-256.

    github header format: 'sha256=<hex_digest>'
    """
    if not secret:
        logger.warning("No GITHUB_WEBHOOK_SECRET configured! Rejecting verification.")
        return False

    if not signature_header or not signature_header.startswith("sha256="):
        logger.warning("Missing or malformed X-Hub-Signature-256 header.")
        return False

    expected_sig = signature_header[7:]  # Strip 'sha256='
    mac = hmac.new(secret.encode("utf-8"), msg=payload_bytes, digestmod=hashlib.sha256)
    calculated_sig = mac.hexdigest()

    return hmac.compare_digest(calculated_sig, expected_sig)
