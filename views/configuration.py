import streamlit as st

from experiments.manual import manual_configuration
from experiments.historical import historical_configuration
from experiments.true_ab import experiment_configuration

from validation.validator import validate_dataset

from components.navbar import show_navbar
from components.hero import show_hero
from components.alerts import info, error
from components.footer import show_footer

from engine.analysis_engine import AnalysisEngine
from database.repository import history_enabled, save_analysis
from components.google_connection import connect_google_analytics
from components.property_selector import show_property_selector


MODE_LABELS = {
    "manual": "Manual A/B",
    "historical": "Historical Comparison",
    "experiment": "True A/B Experiment",
}


def _go_home(app):
    app["page"] = "home"
    app["mode"] = None
    st.rerun()


def show_configuration(app):

    show_navbar()

    show_hero(
        "Experiment Configuration",
        "Configure the data required for your selected analysis.",
    )

    info(
        f"Project: {app['project_name'] or 'Not specified'}  ·  "
        f"Analysis Mode: {MODE_LABELS.get(app['mode'], app['mode'])}"
    )

    # =========================================================
    # GA4 CONNECTION (only for GA4-backed modes)
    # =========================================================

    if app["mode"] in ["historical", "experiment"]:

        properties = connect_google_analytics(app)

        if properties:

            selected_property = show_property_selector(properties)

            if selected_property:
                app["ga4"] = selected_property

    # =========================================================
    # MODE CONFIGURATION
    # =========================================================

    if app["mode"] == "manual":
        dataset = manual_configuration()

    elif app["mode"] == "historical":
        dataset = historical_configuration(app)

    elif app["mode"] == "experiment":
        dataset = experiment_configuration(app)

    else:
        st.error("Unknown analysis mode.")
        if st.button("← Back to Home", key="config_unknown_back"):
            _go_home(app)
        return

    dataset.project_name = app["project_name"]

    # =========================================================
    # ACTIONS
    # =========================================================

    st.divider()

    col1, col2 = st.columns(2)

    run_clicked = col1.button(
        "Run Analysis",
        type="primary",
        width="stretch",
        key="config_run",
    )

    if col2.button("← Back", width="stretch", key="config_back"):
        _go_home(app)

    if run_clicked:

        is_valid, errors = validate_dataset(dataset)

        if not is_valid:
            for message in errors:
                error(message)

        else:
            try:
                result = AnalysisEngine(dataset).run()

            except Exception as exc:
                error(f"Analysis failed: {exc}")

            else:
                app["dataset"] = dataset
                app["results"] = result
                app["page"] = "dashboard"

                if history_enabled():
                    try:
                        save_analysis(dataset, result)
                    except Exception:
                        pass  # history is a convenience; never block the result

                st.rerun()

    show_footer()
