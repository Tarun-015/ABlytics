from types import SimpleNamespace as NS

from ga4.parser import GA4Parser
from ga4.fetcher import STANDARD_METRICS


def _row(dims, values):
    return NS(dimension_values=[NS(value=d) for d in dims],
              metric_values=[NS(value=str(v)) for v in values])


VALUES = {"sessions": 1000, "totalUsers": 800, "newUsers": 300, "keyEvents": 140,
          "userKeyEventRate": 0.05, "bounceRate": 0.42, "averageSessionDuration": 95.5,
          "totalRevenue": 1234.5}


def test_build_variant_data_maps_ga4_names():
    resp = NS(rows=[_row([], [VALUES[m] for m in STANDARD_METRICS])])
    v = GA4Parser().build_variant_data(resp, STANDARD_METRICS)
    assert (v.sessions, v.users, v.new_users) == (1000, 800, 300)
    # Conversion Rate uses converting USERS (5% of 800), not the 140 key events,
    # so it is a valid proportion even when users convert more than once.
    assert v.conversions == 40
    assert v.key_events == 140
    assert v.visitors == 800
    assert v.bounces == 420
    assert v.revenue == 1234.5


def test_legacy_metric_names_still_work():
    legacy = {"keyEvents": "conversions", "userKeyEventRate": "userConversionRate"}
    names = [legacy.get(m, m) for m in STANDARD_METRICS]
    inverse = {v: k for k, v in legacy.items()}
    resp = NS(rows=[_row([], [VALUES[inverse.get(m, m)] for m in names])])
    v = GA4Parser().build_variant_data(resp, names)
    assert (v.conversions, v.key_events) == (40, 140)


def test_conversion_rate_never_exceeds_100_percent_with_repeat_converters():
    from core.schema import StandardDataset
    from validation.validator import validate_dataset
    vals = dict(VALUES, keyEvents=5000, userKeyEventRate=0.3)  # more events than users
    resp = NS(rows=[_row([], [vals[m] for m in STANDARD_METRICS])])
    v = GA4Parser().build_variant_data(resp, STANDARD_METRICS)
    ds = StandardDataset(source="historical", selected_metrics=["Conversion Rate"],
                         variant_a=v, variant_b=v,
                         meta={"period_a": {"start": 1, "end": 2},
                               "period_b": {"start": 1, "end": 2}, "data_fetched": True})
    assert validate_dataset(ds) == (True, [])


def test_rows_split_by_variant_and_missing_variant_is_none():
    resp = NS(rows=[_row(["Control"], [VALUES[m] for m in STANDARD_METRICS])])
    a, b = GA4Parser().build_variant_data_from_rows(resp, "Control", "Treatment", STANDARD_METRICS)
    assert a.users == 800
    assert b is None


def test_empty_response_gives_empty_variant():
    assert GA4Parser().build_variant_data(NS(rows=[]), STANDARD_METRICS).sessions == 0
