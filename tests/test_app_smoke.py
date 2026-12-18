"""
End-to-end smoke tests of the Streamlit website itself, run headlessly with
streamlit.testing.AppTest. GA4 is mocked so these run in CI without Google
credentials.
"""

from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from streamlit.testing.v1 import AppTest

from ga4.fetcher import STANDARD_METRICS

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _start():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception, at.exception
    return at


def _page(at):
    return at.session_state["app"]["page"]


def _button(at, key):
    return at.button(key=key)


def _assert_ok(at):
    assert not at.exception, [e.value for e in at.exception]


# ---------------------------------------------------------------------------
# Navigation
# ---------------------------------------------------------------------------

def test_home_renders():
    at = _start()
    assert _page(at) == "home"
    labels = [b.label for b in at.button]
    assert {"Use Manual A/B", "Use Historical", "Use True A/B"} <= set(labels)


@pytest.mark.parametrize("key,page", [("nav_analytics", "analytics"), ("nav_documentation", "documentation")])
def test_navbar_pages_render(key, page):
    at = _start()
    _button(at, key).click().run()
    _assert_ok(at)
    assert _page(at) == page


def test_back_button_returns_home():
    at = _start()
    _button(at, "home_manual").click().run()
    assert _page(at) == "configure"
    _button(at, "config_back").click().run()
    _assert_ok(at)
    assert _page(at) == "home"


# ---------------------------------------------------------------------------
# Manual A/B pipeline
# ---------------------------------------------------------------------------

def test_manual_analysis_reaches_dashboard():
    at = _start()
    _button(at, "home_manual").click().run()
    _button(at, "config_run").click().run()
    _assert_ok(at)
    assert _page(at) == "dashboard"
    verdict = at.session_state["app"]["results"]["statistics"]["overall_verdict"]
    assert verdict  # dashboard rendered a verdict
    assert any("Export" in m.value for m in at.markdown)


def test_manual_all_metrics_reaches_dashboard():
    at = _start()
    _button(at, "home_manual").click().run()
    at.multiselect(key="manual_metrics").set_value(
        ["Conversion Rate", "CTR", "Bounce Rate", "New User Rate", "Revenue Per Session",
         "Average Session Duration", "Funnel Completion Rate", "Drop-off Rate"]
    ).run()
    _assert_ok(at)
    # Sessions is shared by Bounce Rate and Revenue Per Session: rendered once per variant.
    assert len([n for n in at.number_input if n.label == "Sessions"]) == 2
    _button(at, "config_run").click().run()
    _assert_ok(at)
    assert _page(at) == "dashboard"


def test_invalid_input_shows_error_and_no_crash():
    at = _start()
    _button(at, "home_manual").click().run()
    at.multiselect(key="manual_metrics").set_value(["Bounce Rate"]).run()
    at.number_input(key="manual_a_bounces").set_value(999999).run()
    _button(at, "config_run").click().run()
    _assert_ok(at)
    assert _page(at) == "configure"
    assert any("cannot exceed 100%" in e.value for e in at.error)


def test_new_analysis_returns_home():
    at = _start()
    _button(at, "home_manual").click().run()
    _button(at, "config_run").click().run()
    at.run()  # refresh the element tree after the page switch (older AppTest keeps stale widgets)
    _button(at, "dashboard_new_analysis").click().run()
    _assert_ok(at)
    assert _page(at) == "home"


# ---------------------------------------------------------------------------
# GA4 modes (mocked)
# ---------------------------------------------------------------------------

def _row(dims, sessions, users, events):
    vals = {"sessions": sessions, "totalUsers": users, "newUsers": users // 3, "keyEvents": events,
            "bounceRate": 0.4, "averageSessionDuration": 80, "totalRevenue": 100.0}
    return NS(dimension_values=[NS(value=d) for d in dims],
              metric_values=[NS(value=str(vals[m])) for m in STANDARD_METRICS])


class FakeFetcher:
    def __init__(self, credentials, property_id):
        self.calls = 0

    def run_standard_report(self, start_date, end_date, dimensions=None):
        if dimensions:
            rows = [_row(["Control"], 5000, 4000, 200), _row(["Treatment"], 5000, 4000, 260)]
        else:
            rows = [_row([], 5000, 4000, 200)]
        return NS(rows=rows), list(STANDARD_METRICS)


@pytest.fixture
def mock_ga4(monkeypatch):
    import ga4.auth, ga4.client, experiments.historical, experiments.true_ab

    props = [{"account_name": "Acct", "account_id": "accounts/1", "property_name": "Site",
              "property_id": "123", "property_resource": "properties/123"}]

    monkeypatch.setattr(ga4.auth, "get_credentials", lambda: object())
    monkeypatch.setattr(ga4.client, "GA4Client", lambda creds: NS(list_properties=lambda: props))
    monkeypatch.setattr(experiments.historical, "GA4Fetcher", FakeFetcher)
    monkeypatch.setattr(experiments.true_ab, "GA4Fetcher", FakeFetcher)


def test_ga4_mode_without_credentials_degrades_gracefully():
    at = _start()
    _button(at, "home_historical").click().run()
    _assert_ok(at)
    assert any("not configured" in w.value for w in at.warning)
    _button(at, "config_run").click().run()
    _assert_ok(at)
    assert _page(at) == "configure"


def test_historical_fetch_then_analyse(mock_ga4):
    at = _start()
    _button(at, "home_historical").click().run()
    _assert_ok(at)
    _button(at, "config_run").click().run()
    assert any("Fetch the GA4 data" in e.value for e in at.error)
    _button(at, "historical_fetch").click().run()
    _assert_ok(at)
    _button(at, "config_run").click().run()
    _assert_ok(at)
    assert _page(at) == "dashboard"


def test_true_ab_fetch_then_analyse(mock_ga4):
    at = _start()
    _button(at, "home_true_ab").click().run()
    at.text_input(key="true_ab_experiment_name").input("CTA test").run()
    _button(at, "true_ab_fetch").click().run()
    _assert_ok(at)
    assert not at.error, [e.value for e in at.error]
    _button(at, "config_run").click().run()
    _assert_ok(at)
    assert _page(at) == "dashboard"
    stats = at.session_state["app"]["results"]["statistics"]["per_metric"]
    assert stats["Conversion Rate"]["tested"]
