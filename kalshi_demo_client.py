"""Read-only connector for a user's Kalshi DEMO account.

This module deliberately exposes no production host and no order-entry method.
"""
import base64
import time
from urllib.parse import urlsplit

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, padding, rsa

DEMO_READ_BASE_URL = "https://external-api-read.demo.kalshi.co"
BALANCE_PATH = "/trade-api/v2/portfolio/balance"
USER_AGENT = "KalshiAIResearch-Demo/1.0"


def _load_private_key(private_key_pem):
    if not private_key_pem or not str(private_key_pem).strip():
        raise ValueError("Kalshi demo private key is missing.")
    try:
        return serialization.load_pem_private_key(
            str(private_key_pem).replace("\\n", "\n").encode("utf-8"),
            password=None,
        )
    except (TypeError, ValueError) as error:
        raise ValueError("The Kalshi demo private key is not a valid PEM key.") from error


def _sign(private_key, message):
    payload = message.encode("utf-8")
    if isinstance(private_key, ed25519.Ed25519PrivateKey):
        signature = private_key.sign(payload)
    elif isinstance(private_key, rsa.RSAPrivateKey):
        signature = private_key.sign(
            payload,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=hashes.SHA256().digest_size,
            ),
            hashes.SHA256(),
        )
    else:
        raise ValueError("Unsupported key type. Use an Ed25519 or RSA Kalshi API key.")
    return base64.b64encode(signature).decode("ascii")


def build_auth_headers(key_id, private_key_pem, method, path, timestamp_ms=None):
    """Build Kalshi signed headers; query parameters are excluded from signing."""
    if not key_id or not str(key_id).strip():
        raise ValueError("Kalshi demo API key ID is missing.")
    timestamp = str(int(timestamp_ms if timestamp_ms is not None else time.time() * 1000))
    path_without_query = urlsplit(path).path
    message = f"{timestamp}{method.upper()}{path_without_query}"
    private_key = _load_private_key(private_key_pem)
    return {
        "KALSHI-ACCESS-KEY": str(key_id).strip(),
        "KALSHI-ACCESS-TIMESTAMP": timestamp,
        "KALSHI-ACCESS-SIGNATURE": _sign(private_key, message),
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }


def get_demo_balance(key_id, private_key_pem, timeout=15):
    """Read the authenticated demo-account balance. Never contacts production."""
    headers = build_auth_headers(
        key_id, private_key_pem, "GET", BALANCE_PATH
    )
    response = requests.get(
        f"{DEMO_READ_BASE_URL}{BALANCE_PATH}",
        headers=headers,
        timeout=timeout,
    )
    if response.status_code in (401, 403):
        raise RuntimeError(
            "Kalshi rejected the demo credentials or their read permission. "
            "Confirm that this is a DEMO API key with account-read access."
        )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError("Kalshi returned an unexpected balance response.")
    return payload
