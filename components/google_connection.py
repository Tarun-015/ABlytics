import streamlit as st


def connect_google_analytics(app):
    """
    Connect to Google Analytics only when the user selects
    Historical Comparison or True A/B Experiment.

    Credentials and the property list are cached in the app session so
    the OAuth flow and the Admin API call run once, not on every
    Streamlit rerun (every widget interaction).

    The Home page and Manual A/B mode do not require GA4.
    """

    if app.get("ga4_properties") is not None:
        return app["ga4_properties"]

    try:
        from ga4.auth import get_credentials
        from ga4.client import GA4Client

        with st.spinner("Connecting to Google Analytics..."):
            credentials = get_credentials()
            properties = GA4Client(credentials).list_properties()

    except FileNotFoundError:
        st.warning(
            "Google Analytics is not configured for this deployment "
            "(no OAuth client `credentials.json`). GA4 modes need to be "
            "run locally with Google credentials. You can still use "
            "Manual A/B Analysis."
        )
        return None

    except Exception as e:
        st.error(f"Google Analytics connection failed: {e}")
        return None

    app["ga4_credentials"] = credentials
    app["ga4_properties"] = properties

    return properties
