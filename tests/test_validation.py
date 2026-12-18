from core.schema import StandardDataset, VariantData, FunnelStep
from validation.validator import validate_dataset
from engine.analysis_engine import AnalysisEngine


def _manual(metrics, a=None, b=None, steps=None):
    return StandardDataset(
        source="manual", selected_metrics=metrics,
        variant_a=a or VariantData(), variant_b=b or VariantData(),
        funnel_steps=steps or [],
    )


def test_valid_conversion_dataset_passes_and_runs():
    ds = _manual(["Conversion Rate"],
                 VariantData(visitors=5000, conversions=250),
                 VariantData(visitors=5000, conversions=300))
    ok, errors = validate_dataset(ds)
    assert ok, errors
    result = AnalysisEngine(ds).run()
    assert result["statistics"]["per_metric"]["Conversion Rate"]["tested"]


def test_rate_above_100_percent_is_rejected():
    ds = _manual(["Bounce Rate"],
                 VariantData(sessions=100, bounces=150),
                 VariantData(sessions=100, bounces=40))
    ok, errors = validate_dataset(ds)
    assert not ok
    assert any("cannot exceed 100%" in e for e in errors)


def test_engine_does_not_crash_on_impossible_rate():
    # Defense in depth: even unvalidated, the stats engine must not raise.
    ds = _manual(["Bounce Rate"],
                 VariantData(sessions=100, bounces=150),
                 VariantData(sessions=100, bounces=40))
    result = AnalysisEngine(ds).run()
    assert result["statistics"]["per_metric"]["Bounce Rate"]["tested"] is False


def test_increasing_funnel_is_rejected():
    steps = [FunnelStep("Land", 100, 100), FunnelStep("Buy", 150, 50)]
    ds = _manual(["Funnel Completion Rate", "Drop-off Rate"], steps=steps)
    ok, errors = validate_dataset(ds)
    assert not ok
    assert len([e for e in errors if "must not increase" in e]) == 1


def test_ga4_modes_require_fetched_data():
    ds = StandardDataset(
        source="historical", selected_metrics=["Conversion Rate"],
        variant_a=VariantData(), variant_b=VariantData(),
        meta={"period_a": {"start": 1, "end": 2}, "period_b": {"start": 1, "end": 2},
              "data_fetched": False},
    )
    ok, errors = validate_dataset(ds)
    assert not ok
    assert any("Fetch the GA4 data" in e for e in errors)
