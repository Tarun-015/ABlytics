from types import SimpleNamespace as NS

from ga4.parser import GA4Parser
from ga4.fetcher import STANDARD_METRICS


def _row(dims, values):
    return NS(dimension_values=[NS(value=d) for d in dims],
              metric_values=[NS(value=str(v)) for v in values])


VALUES = {"sessions": 1000, "totalUsers": 800, "newUsers": 300, "keyEvents": 40,
          "bounceRate": 0.42, "averageSessionDuration": 95.5, "totalRevenue": 1234.5}


def test_build_variant_data_maps_ga4_names():
    resp = NS(rows=[_row([], [VALUES[m] for m in STANDARD_METRICS])])
    v = GA4Parser().build_variant_data(resp, STANDARD_METRICS)
    assert (v.sessions, v.users, v.new_users, v.conversions) == (1000, 800, 300, 40)
    assert v.visitors == 800          # Conversion Rate denominator is populated
    assert v.bounces == 420
    assert v.revenue == 1234.5


def test_legacy_conversions_metric_name_still_works():
    names = ["conversions" if m == "keyEvents" else m for m in STANDARD_METRICS]
    resp = NS(rows=[_row([], [VALUES.get(m, 40) for m in names])])
    assert GA4Parser().build_variant_data(resp, names).conversions == 40


def test_rows_split_by_variant_and_missing_variant_is_none():
    resp = NS(rows=[_row(["Control"], [VALUES[m] for m in STANDARD_METRICS])])
    a, b = GA4Parser().build_variant_data_from_rows(resp, "Control", "Treatment", STANDARD_METRICS)
    assert a.users == 800
    assert b is None


def test_empty_response_gives_empty_variant():
    assert GA4Parser().build_variant_data(NS(rows=[]), STANDARD_METRICS).sessions == 0
