from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest,
)
from google.api_core.exceptions import InvalidArgument
from google.oauth2.credentials import Credentials


# Metrics ABlytics needs from GA4 to populate a VariantData.
# "keyEvents" replaced the deprecated "conversions" metric in 2024.
STANDARD_METRICS = [
    "sessions",
    "totalUsers",
    "newUsers",
    "keyEvents",
    "bounceRate",
    "averageSessionDuration",
    "totalRevenue",
]


class GA4Fetcher:

    def __init__(
        self,
        credentials: Credentials,
        property_id: str
    ):

        self.property_id = property_id

        self.client = BetaAnalyticsDataClient(
            credentials=credentials
        )

    def run_report(
        self,
        start_date: str,
        end_date: str,
        dimensions: list[str],
        metrics: list[str]
    ):

        request = RunReportRequest(
            property=f"properties/{self.property_id}",
            dimensions=[Dimension(name=d) for d in dimensions],
            metrics=[Metric(name=m) for m in metrics],
            date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
        )

        return self.client.run_report(request)

    def run_standard_report(
        self,
        start_date: str,
        end_date: str,
        dimensions: list[str] | None = None,
    ):
        """Fetch STANDARD_METRICS. Falls back to the legacy "conversions"
        metric name for properties where "keyEvents" is rejected.
        Returns (response, metric_names_used)."""

        dimensions = dimensions or []
        metrics = list(STANDARD_METRICS)

        try:
            return self.run_report(start_date, end_date, dimensions, metrics), metrics
        except InvalidArgument:
            metrics = ["conversions" if m == "keyEvents" else m for m in metrics]
            return self.run_report(start_date, end_date, dimensions, metrics), metrics
