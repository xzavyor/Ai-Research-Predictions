"""Safe resolution of Supabase settings for the Streamlit app."""

import base64
import json


DEFAULT_APP_URL = "https://kalshi-ai-dashboard-mnrvatzzoikgdgktpvbgsl.streamlit.app"


def _first_nonempty(*values):
    for value in values:
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _is_privileged_key(value):
    key = str(value or "").strip()
    if key.startswith("sb_secret_"):
        return True
    parts = key.split(".")
    if len(parts) == 3:
        try:
            payload = parts[1] + "=" * (-len(parts[1]) % 4)
            claims = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")))
            return claims.get("role") == "service_role"
        except Exception:
            return False
    return False


def read_supabase_settings(secrets):
    """Read nested or top-level Streamlit secrets, rejecting privileged keys."""
    root = secrets if hasattr(secrets, "get") else {}
    nested = root.get("supabase", {})
    if not hasattr(nested, "get"):
        nested = {}

    url = _first_nonempty(
        nested.get("url"),
        root.get("SUPABASE_URL"),
        root.get("supabase_url"),
    )
    key = _first_nonempty(
        nested.get("publishable_key"),
        nested.get("anon_key"),
        root.get("SUPABASE_KEY"),
        root.get("SUPABASE_PUBLISHABLE_KEY"),
        root.get("SUPABASE_ANON_KEY"),
    )
    if _is_privileged_key(key):
        key = ""

    app_url = _first_nonempty(
        nested.get("app_url"),
        root.get("APP_URL"),
        DEFAULT_APP_URL,
    )
    return {"url": url, "key": key, "app_url": app_url}

class StreamlitAuthStorage:
    """Keep Supabase PKCE/session values inside one Streamlit browser session."""

    def __init__(self, session_state, prefix="__supabase_auth__"):
        self._session_state = session_state
        self._prefix = prefix

    def get_item(self, key):
        return self._session_state.get(f"{self._prefix}{key}")

    def set_item(self, key, value):
        self._session_state[f"{self._prefix}{key}"] = value

    def remove_item(self, key):
        self._session_state.pop(f"{self._prefix}{key}", None)
