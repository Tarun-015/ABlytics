"""
Google Analytics authentication.

Three ways to authenticate, checked in this order:

1. SERVICE ACCOUNT (deployed or local, simplest for your own properties)
   Streamlit secret `[gcp_service_account]` holding the service-account JSON
   key. Add the service account's email as a Viewer on each GA4 property.
   No sign-in screen; everyone using the app sees those properties.

2. WEB OAUTH (deployed, each user signs in with their own Google account)
   Streamlit secret `[google_oauth]` with client_id, client_secret and
   redirect_uri (the app's own URL, e.g. https://ablytics-tarun.streamlit.app).
   The OAuth client must be of type "Web application" with that exact
   redirect URI registered. Tokens live only in the user's session.

3. LOCAL DESKTOP OAUTH (running on your own machine)
   `credentials.json` (an OAuth "Desktop app" client) in the project root.
   Opens a browser on this machine and caches token.json. This cannot work
   on a hosted server, which has no browser, which is why it is last.
"""

import base64
import hashlib
import hmac
import json
from pathlib import Path

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request


BASE_DIR = Path(__file__).resolve().parent.parent

CREDENTIALS_FILE = BASE_DIR / "credentials.json"
TOKEN_FILE = BASE_DIR / "token.json"

SCOPES = [
    "https://www.googleapis.com/auth/analytics.readonly"
]


class AuthRequired(Exception):
    """Raised when web OAuth is configured but the user hasn't signed in yet."""


# =========================================================
# Secrets
# =========================================================

def _secrets() -> dict:
    """Streamlit secrets as a plain dict; {} when unavailable (e.g. CLI use)."""
    try:
        import streamlit as st
        return {k: dict(v) if hasattr(v, "keys") else v for k, v in st.secrets.items()}
    except Exception:
        return {}


def auth_mode() -> str | None:
    secrets = _secrets()
    if secrets.get("gcp_service_account"):
        return "service_account"
    oauth = secrets.get("google_oauth") or {}
    if oauth.get("client_id") and oauth.get("client_secret") and oauth.get("redirect_uri"):
        return "web"
    if CREDENTIALS_FILE.exists():
        return "local"
    return None


# =========================================================
# 1. Service account
# =========================================================

def _service_account_credentials():
    from google.oauth2 import service_account

    info = dict(_secrets()["gcp_service_account"])
    return service_account.Credentials.from_service_account_info(info, scopes=SCOPES)


# =========================================================
# 2. Web OAuth
# =========================================================

def _web_config() -> dict:
    return dict(_secrets()["google_oauth"])


def _flow():
    from google_auth_oauthlib.flow import Flow

    cfg = _web_config()
    client_config = {
        "web": {
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [cfg["redirect_uri"]],
        }
    }
    # PKCE is off on purpose: the sign-in returns in a new browser session,
    # so a per-session code verifier would be lost. This is a confidential
    # web client, authenticated by its client secret instead.
    return Flow.from_client_config(
        client_config,
        scopes=SCOPES,
        redirect_uri=cfg["redirect_uri"],
        autogenerate_code_verifier=False,
    )


def _sign(payload: bytes) -> str:
    key = _web_config()["client_secret"].encode()
    return hmac.new(key, payload, hashlib.sha256).hexdigest()[:32]


def encode_state(data: dict) -> str:
    """OAuth `state`: the app context to restore after the redirect, signed
    with the client secret so a forged callback is rejected."""
    payload = base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")
    return f"{payload}.{_sign(payload.encode())}"


def decode_state(state: str) -> dict | None:
    try:
        payload, sig = state.rsplit(".", 1)
    except (ValueError, AttributeError):
        return None
    if not hmac.compare_digest(sig, _sign(payload.encode())):
        return None
    padded = payload + "=" * (-len(payload) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(padded))
    except ValueError:
        return None


def authorization_url(context: dict) -> str:
    url, _ = _flow().authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=encode_state(context),
    )
    return url


def exchange_code(code: str) -> Credentials:
    flow = _flow()
    flow.fetch_token(code=code)
    return flow.credentials


# =========================================================
# 3. Local desktop OAuth
# =========================================================

def _local_credentials():

    credentials = None

    if TOKEN_FILE.exists():
        credentials = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if credentials and credentials.valid:
        return credentials

    if credentials and credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())

    else:
        if not CREDENTIALS_FILE.exists():
            raise FileNotFoundError(
                "credentials.json was not found in the ABlytics project root."
            )

        from google_auth_oauthlib.flow import InstalledAppFlow

        flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
        credentials = flow.run_local_server(
            host="127.0.0.1",
            bind_addr="127.0.0.1",
            port=0,
            open_browser=True,
        )

    TOKEN_FILE.write_text(credentials.to_json())

    return credentials


# =========================================================
# Entry point
# =========================================================

def get_credentials(session_credentials=None):
    """
    Return credentials for the configured auth mode.

    session_credentials: credentials already obtained by the web sign-in for
    this user's session (web mode only). Raises AuthRequired in web mode
    when the user hasn't signed in, and FileNotFoundError when nothing is
    configured at all.
    """

    mode = auth_mode()

    if mode == "service_account":
        return _service_account_credentials()

    if mode == "web":
        if session_credentials is None:
            raise AuthRequired("Sign in with Google to continue.")
        if not session_credentials.valid and session_credentials.refresh_token:
            session_credentials.refresh(Request())
        return session_credentials

    return _local_credentials()
