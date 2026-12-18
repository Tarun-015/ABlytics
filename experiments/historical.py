from datetime import date, timedelta

import streamlit as st

from config.constants import GA4_SUPPORTED_METRICS
from core.schema import StandardDataset, VariantData
from ga4.auth import get_credentials
from ga4.fetcher import GA4Fetcher
from ga4.parser import GA4Parser


def _show_variant_summary(title: str, variant: VariantData):
    st.markdown(f"#### {title}")
    c1, c2, c3 = st.columns(3)
    c1.metric("Sessions", f"{variant.sessions:,}")
    c2.metric("Users", f"{variant.users:,}")
    c3.metric("Converting users", f"{variant.conversions:,}",
              help=f"Users with at least one key event ({variant.key_events:,} key events in total).")


def historical_configuration(app) -> StandardDataset:

    st.subheader("Historical Comparison")

    st.info(
        "Compare two GA4 date ranges. "
        "This is a historical comparison, not a simultaneous A/B experiment."
    )

    ga4_property = app.get("ga4")

    if not ga4_property:
        st.warning("Connect Google Analytics and select a GA4 property first.")
        return StandardDataset(
            source="historical",
            selected_metrics=[],
            variant_a=VariantData(),
            variant_b=VariantData(),
        )

    property_id = ga4_property["property_id"]

    st.success(
        f"Connected property: {ga4_property['property_name']} ({property_id})"
    )

    # -------------------------------------------------
    # Date ranges (default: previous 14 days vs the 14 before that)
    # -------------------------------------------------

    yesterday = date.today() - timedelta(days=1)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### Period A")
        start_a = st.date_input("Start Date (A)", value=yesterday - timedelta(days=27), key="historical_start_a")
        end_a = st.date_input("End Date (A)", value=yesterday - timedelta(days=14), key="historical_end_a")

    with col2:
        st.markdown("### Period B")
        start_b = st.date_input("Start Date (B)", value=yesterday - timedelta(days=13), key="historical_start_b")
        end_b = st.date_input("End Date (B)", value=yesterday, key="historical_end_b")

    st.divider()

    selected_metrics = st.multiselect(
        "Select Metrics",
        GA4_SUPPORTED_METRICS,
        default=["Conversion Rate"],
        key="historical_metrics",
        help="CTR and funnel metrics need data GA4 doesn't provide here; use Manual A/B for those.",
    )

    dates_ok = start_a <= end_a and start_b <= end_b

    if start_a > end_a:
        st.error("Period A start date cannot be after its end date.")

    if start_b > end_b:
        st.error("Period B start date cannot be after its end date.")

    # -------------------------------------------------
    # Fetch GA4 data
    # -------------------------------------------------

    fetch_key = (property_id, start_a, end_a, start_b, end_b)

    if st.button("Fetch GA4 Data", width="stretch", disabled=not dates_ok, key="historical_fetch"):

        try:
            with st.spinner("Fetching GA4 data..."):

                credentials = app.get("ga4_credentials") or get_credentials(app.get("ga4_web_credentials"))
                fetcher = GA4Fetcher(credentials=credentials, property_id=property_id)
                parser = GA4Parser()

                response_a, names_a = fetcher.run_standard_report(start_a.isoformat(), end_a.isoformat())
                response_b, names_b = fetcher.run_standard_report(start_b.isoformat(), end_b.isoformat())

                app["historical_variants"] = {
                    "key": fetch_key,
                    "variant_a": parser.build_variant_data(response_a, names_a),
                    "variant_b": parser.build_variant_data(response_b, names_b),
                }

            st.success("GA4 data fetched successfully.")

        except Exception as e:
            st.error(f"Unable to fetch GA4 data: {e}")

    # -------------------------------------------------
    # Fetched data (only if it matches the current date ranges)
    # -------------------------------------------------

    historical_data = app.get("historical_variants")
    data_fetched = bool(historical_data) and historical_data.get("key") == fetch_key

    if data_fetched:
        variant_a = historical_data["variant_a"]
        variant_b = historical_data["variant_b"]

        st.divider()
        st.markdown("### Retrieved Data")
        col1, col2 = st.columns(2)
        with col1:
            _show_variant_summary("Period A", variant_a)
        with col2:
            _show_variant_summary("Period B", variant_b)

    else:
        if historical_data:
            st.caption("Date range or property changed since the last fetch — fetch again.")
        variant_a = VariantData()
        variant_b = VariantData()

    return StandardDataset(
        source="historical",
        selected_metrics=selected_metrics,
        variant_a=variant_a,
        variant_b=variant_b,
        project_name=app.get("project_name", ""),
        variant_a_label=f"Period A ({start_a} to {end_a})",
        variant_b_label=f"Period B ({start_b} to {end_b})",
        meta={
            "period_a": {"start": start_a, "end": end_a},
            "period_b": {"start": start_b, "end": end_b},
            "property_id": property_id,
            "property_name": ga4_property["property_name"],
            "data_fetched": data_fetched,
        },
    )
