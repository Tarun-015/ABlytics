import streamlit as st


GA4_SESSION_KEYS = ("ga4", "ga4_credentials", "ga4_web_credentials", "ga4_properties",
                    "historical_variants", "true_ab_variants")


def handle_oauth_callback(app):
    """Complete a web OAuth sign-in when Google redirects back to the app.

    Runs on every page load before routing; does nothing unless the URL
    carries an OAuth response. The `state` restores which mode and project
    the user was configuring, since the redirect starts a new session."""

    params = st.query_params

    if "error" in params and "state" in params:
        st.query_params.clear()
        app["ga4_auth_error"] = f"Google sign-in was not completed ({params.get('error')})."
        return

    if "code" not in params or "state" not in params:
        return

    from ga4.auth import auth_mode, decode_state, exchange_code

    code, state = params.get("code"), params.get("state")
    st.query_params.clear()

    if auth_mode() != "web":
        return

    context = decode_state(state)

    if context is None:
        app["ga4_auth_error"] = "Google sign-in response could not be verified. Please try again."
        return

    try:
        app["ga4_web_credentials"] = exchange_code(code)
    except Exception as e:
        app["ga4_auth_error"] = f"Google sign-in failed: {e}"
        return

    if context.get("mode") in ("historical", "experiment"):
        app["mode"] = context["mode"]
        app["page"] = "configure"
    app["project_name"] = context.get("project_name", app.get("project_name", ""))

    st.rerun()


def _sign_out(app):
    for key in GA4_SESSION_KEYS:
        app.pop(key, None)


def connect_google_analytics(app):
    """
    Connect to Google Analytics only when the user selects
    Historical Comparison or True A/B Experiment.

    Credentials and the property list are cached in the app session so
    authentication and the Admin API call run once, not on every
    Streamlit rerun (every widget interaction).

    The Home page and Manual A/B mode do not require GA4.
    """

    from ga4.auth import AuthRequired, auth_mode, authorization_url, get_credentials

    if app.get("ga4_auth_error"):
        st.error(app.pop("ga4_auth_error"))

    mode = auth_mode()

    if app.get("ga4_properties") is not None:
        if mode == "web" and st.button("Sign out of Google", key="ga4_sign_out"):
            _sign_out(app)
            st.rerun()
        return app["ga4_properties"]

    if mode is None:
        st.warning(
            "Google Analytics isn't set up for this deployment yet, so the GA4 "
            "modes can't connect. The app owner needs to add a service account "
            "or Google OAuth client to the app's secrets (see the README, "
            "\"Connecting Google Analytics\"). Manual A/B Analysis works without it."
        )
        return None

    try:
        from ga4.client import GA4Client

        with st.spinner("Connecting to Google Analytics..."):
            credentials = get_credentials(app.get("ga4_web_credentials"))
            properties = GA4Client(credentials).list_properties()

    except AuthRequired:
        st.markdown("#### Connect Google Analytics")
        st.caption(
            "Sign in with a Google account that has access to the GA4 property. "
            "ABlytics only requests read-only Analytics access, and the sign-in "
            "lasts for this browser session only."
        )
        st.link_button(
            "Sign in with Google",
            authorization_url({"mode": app.get("mode"), "project_name": app.get("project_name", "")}),
            type="primary",
        )
        st.caption("Sign-in opens in a new tab and continues there.")
        return None

    except Exception as e:
        st.error(f"Google Analytics connection failed: {e}")
        return None

    if not properties and mode == "service_account":
        st.warning(
            "The service account can't see any GA4 properties. In GA4, open "
            "Admin → Property access management and add the service account's "
            "email address as a Viewer."
        )

    app["ga4_credentials"] = credentials
    app["ga4_properties"] = properties

    return properties
