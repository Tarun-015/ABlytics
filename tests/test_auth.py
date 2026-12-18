import pytest

import ga4.auth as auth


@pytest.fixture
def web_secrets(monkeypatch):
    monkeypatch.setattr(auth, "_secrets", lambda: {"google_oauth": {
        "client_id": "id.apps.googleusercontent.com", "client_secret": "s3cret",
        "redirect_uri": "https://example.streamlit.app"}})


def test_auth_mode_priority(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "CREDENTIALS_FILE", tmp_path / "missing.json")
    monkeypatch.setattr(auth, "_secrets", lambda: {})
    assert auth.auth_mode() is None

    monkeypatch.setattr(auth, "_secrets", lambda: {"google_oauth": {"client_id": "a", "client_secret": "b", "redirect_uri": "c"}})
    assert auth.auth_mode() == "web"

    monkeypatch.setattr(auth, "_secrets", lambda: {"gcp_service_account": {"type": "service_account"},
                                                   "google_oauth": {"client_id": "a", "client_secret": "b", "redirect_uri": "c"}})
    assert auth.auth_mode() == "service_account"


def test_state_round_trip_and_tamper_rejected(web_secrets):
    state = auth.encode_state({"mode": "historical", "project_name": "CTA"})
    assert auth.decode_state(state) == {"mode": "historical", "project_name": "CTA"}
    payload, sig = state.rsplit(".", 1)
    assert auth.decode_state(payload + "." + "0" * len(sig)) is None
    assert auth.decode_state("garbage") is None


def test_authorization_url_targets_google_with_redirect(web_secrets):
    url = auth.authorization_url({"mode": "historical"})
    assert url.startswith("https://accounts.google.com/o/oauth2/auth")
    assert "redirect_uri=https%3A%2F%2Fexample.streamlit.app" in url
    assert "analytics.readonly" in url
    assert "code_challenge" not in url  # PKCE off: callback arrives in a new session


def test_web_mode_requires_sign_in(web_secrets):
    with pytest.raises(auth.AuthRequired):
        auth.get_credentials()
