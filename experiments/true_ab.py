from datetime import date, timedelta

import streamlit as st

from config.constants import GA4_SUPPORTED_METRICS
from core.schema import StandardDataset, VariantData
from ga4.auth import get_credentials
from ga4.fetcher import GA4Fetcher
from ga4.parser import GA4Parser


def experiment_configuration(app) -> StandardDataset:

    st.subheader("True A/B Experiment")

    st.info(
        "True A/B Experiment compares simultaneously exposed "
        "Variant A and Variant B users, split by a GA4 dimension."
    )

    ga4_property = app.get("ga4")
    property_id = ga4_property.get("property_id") if ga4_property else None

    if ga4_property:
        st.success(
            f"Connected property: {ga4_property.get('property_name', 'GA4 Property')} ({property_id})"
        )
    else:
        st.warning("Connect a GA4 property before configuring the experiment.")

    st.divider()

    # =========================================================
    # EXPERIMENT
    # =========================================================

    st.markdown("### Experiment")

    experiment_name = st.text_input(
        "Experiment Name",
        placeholder="Homepage CTA Experiment",
        key="true_ab_experiment_name",
    )

    st.markdown("### Experiment Period")

    yesterday = date.today() - timedelta(days=1)
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Start Date", value=yesterday - timedelta(days=13), key="true_ab_start_date")
    with col2:
        end_date = st.date_input("End Date", value=yesterday, key="true_ab_end_date")

    st.divider()

    # =========================================================
    # VARIANTS
    # =========================================================

    st.markdown("### Variants")
    st.caption("These must exactly match the values the GA4 dimension records for each group.")

    col1, col2 = st.columns(2)
    with col1:
        variant_a = st.text_input("Variant A value", value="Control", key="true_ab_variant_a")
    with col2:
        variant_b = st.text_input("Variant B value", value="Treatment", key="true_ab_variant_b")

    variant_dimension = st.text_input(
        "GA4 dimension that identifies the variant",
        value="customEvent:experiment_variant",
        help=(
            "The GA4 Data API name of the dimension holding the Control/Treatment "
            "assignment. Custom event-scoped dimensions are prefixed with "
            "'customEvent:' (user-scoped: 'customUser:')."
        ),
        key="true_ab_variant_dimension",
    ).strip()

    st.divider()

    selected_metrics = st.multiselect(
        "Select Metrics",
        GA4_SUPPORTED_METRICS,
        default=["Conversion Rate"],
        key="true_ab_metrics",
    )

    # =========================================================
    # FETCH
    # =========================================================

    fetch_key = (property_id, start_date, end_date, variant_dimension, variant_a.strip(), variant_b.strip())

    can_fetch = bool(property_id and variant_dimension and variant_a and variant_b and start_date <= end_date)

    if start_date > end_date:
        st.error("Experiment start date cannot be after the end date.")

    if st.button("Fetch Experiment Data", width="stretch", disabled=not can_fetch, key="true_ab_fetch"):
        try:
            with st.spinner("Fetching GA4 experiment data..."):
                credentials = app.get("ga4_credentials") or get_credentials(app.get("ga4_web_credentials"))
                fetcher = GA4Fetcher(credentials=credentials, property_id=property_id)
                response, metric_names = fetcher.run_standard_report(
                    start_date.isoformat(), end_date.isoformat(), dimensions=[variant_dimension]
                )
                found_a, found_b = GA4Parser().build_variant_data_from_rows(
                    response, variant_a, variant_b, metric_names
                )

            seen = [row.dimension_values[0].value for row in response.rows if row.dimension_values]
            missing = [label for label, v in ((variant_a, found_a), (variant_b, found_b)) if v is None]

            if missing:
                st.error(
                    f"No GA4 rows found for: {', '.join(missing)}. "
                    f"Values seen for '{variant_dimension}': {', '.join(seen[:10]) or 'none'}."
                )
            else:
                app["true_ab_variants"] = {"key": fetch_key, "variant_a": found_a, "variant_b": found_b}
                st.success("Experiment data fetched successfully.")

        except Exception as e:
            st.error(f"Unable to fetch GA4 data: {e}")

    fetched = app.get("true_ab_variants")
    data_fetched = bool(fetched) and fetched.get("key") == fetch_key

    if data_fetched:
        va, vb = fetched["variant_a"], fetched["variant_b"]
        st.markdown("### Retrieved Data")
        c1, c2 = st.columns(2)
        c1.metric(f"{variant_a} users", f"{va.users:,}")
        c2.metric(f"{variant_b} users", f"{vb.users:,}")
    else:
        va, vb = VariantData(), VariantData()

    return StandardDataset(
        source="true_ab",
        selected_metrics=selected_metrics,
        variant_a=va,
        variant_b=vb,
        variant_a_label=variant_a or "Variant A",
        variant_b_label=variant_b or "Variant B",
        meta={
            "experiment_name": experiment_name,
            "start_date": start_date,
            "end_date": end_date,
            "variant_dimension": variant_dimension,
            "property_id": property_id,
            "data_fetched": data_fetched,
        },
    )
