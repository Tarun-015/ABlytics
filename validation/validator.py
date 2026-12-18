from config.constants import METRIC_SPECS
from core.schema import StandardDataset


def validate_dataset(
    dataset: StandardDataset,
) -> tuple[bool, list[str]]:

    errors = []

    # =========================================================
    # Basic dataset validation
    # =========================================================

    if not isinstance(dataset, StandardDataset):
        return False, ["Invalid dataset type."]

    if not dataset.selected_metrics:
        errors.append(
            "Select at least one metric."
        )

    # =========================================================
    # Variant validation
    # =========================================================

    if dataset.variant_a is None:
        errors.append(
            "Variant A data is missing."
        )

    if dataset.variant_b is None:
        errors.append(
            "Variant B data is missing."
        )

    # =========================================================
    # True A/B specific validation
    # =========================================================

    if dataset.source == "true_ab":

        experiment_name = dataset.meta.get(
            "experiment_name"
        )

        if not experiment_name:
            errors.append(
                "Enter an experiment name."
            )

        variant_dimension = dataset.meta.get(
            "variant_dimension"
        )

        if not variant_dimension:
            errors.append(
                "Specify the GA4 variant dimension."
            )

        property_id = dataset.meta.get(
            "property_id"
        )

        if not property_id:
            errors.append(
                "Select a GA4 property."
            )

    # =========================================================
    # Historical validation
    # =========================================================

    if dataset.source == "historical":

        period_a = dataset.meta.get(
            "period_a",
            {}
        )

        period_b = dataset.meta.get(
            "period_b",
            {}
        )

        if not period_a.get("start"):
            errors.append(
                "Select Period A start date."
            )

        if not period_a.get("end"):
            errors.append(
                "Select Period A end date."
            )

        if not period_b.get("start"):
            errors.append(
                "Select Period B start date."
            )

        if not period_b.get("end"):
            errors.append(
                "Select Period B end date."
            )

    # =========================================================
    # Date validation
    # =========================================================

    if dataset.source in ["historical", "true_ab"]:

        if dataset.source == "true_ab":

            start = dataset.meta.get(
                "start_date"
            )

            end = dataset.meta.get(
                "end_date"
            )

            if start and end and start > end:

                errors.append(
                    "Experiment start date cannot be "
                    "after the end date."
                )

    # =========================================================
    # GA4 modes: data must actually have been fetched
    # =========================================================

    if dataset.source in ["historical", "true_ab"] and dataset.selected_metrics:
        if not dataset.meta.get("data_fetched"):
            errors.append(
                "Fetch the GA4 data for the current settings before running the analysis."
            )

    # =========================================================
    # Metric data sanity (prevents impossible proportions > 100%,
    # which would otherwise crash the statistics engine)
    # =========================================================

    if dataset.variant_a is not None and dataset.variant_b is not None:
        errors.extend(_metric_data_errors(dataset))

    # =========================================================
    # Final result
    # =========================================================

    return (
        len(errors) == 0,
        errors,
    )


def _metric_data_errors(dataset: StandardDataset) -> list[str]:

    errors = []
    is_manual = dataset.source == "manual"

    for metric_name in dataset.selected_metrics:

        spec = METRIC_SPECS.get(metric_name)

        if spec is None:
            errors.append(f"Unknown metric: {metric_name}.")
            continue

        if spec.kind == "ratio":
            for label, variant in (
                (dataset.variant_a_label, dataset.variant_a),
                (dataset.variant_b_label, dataset.variant_b),
            ):
                num = variant.get(spec.numerator)
                den = variant.get(spec.denominator)

                if num < 0 or den < 0:
                    errors.append(f"{metric_name}: {label} values cannot be negative.")

                elif den == 0 and is_manual:
                    errors.append(f"{metric_name}: {label} {spec.denominator_label} must be greater than 0.")

                elif spec.is_percentage and num > den:
                    errors.append(
                        f"{metric_name}: {label} has {num:,} {spec.numerator_label.lower()} "
                        f"but only {den:,} {spec.denominator_label.lower()} — a rate cannot exceed 100%."
                    )

        elif spec.kind == "funnel":
            steps = dataset.funnel_steps
            if len(steps) < 2:
                errors.append(f"{metric_name}: configure at least 2 funnel steps.")
                continue
            for attr, label in (("count_a", dataset.variant_a_label), ("count_b", dataset.variant_b_label)):
                counts = [getattr(s, attr) for s in steps]
                if counts[0] <= 0:
                    errors.append(f"Funnel: {label} first-step count must be greater than 0.")
                elif any(later > earlier for earlier, later in zip(counts, counts[1:])):
                    errors.append(
                        f"Funnel: {label} step counts must not increase from one step to the next."
                    )

    # Funnel errors are shared by both funnel metrics; report each once.
    return list(dict.fromkeys(errors))
