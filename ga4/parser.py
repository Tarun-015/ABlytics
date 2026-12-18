from typing import Any

from core.schema import VariantData


class GA4Parser:

    def parse_rows(self, response) -> list[dict[str, Any]]:
        """Convert GA4 response rows into simple dictionaries."""

        rows = []

        for row in response.rows:

            dimensions = [
                value.value
                for value in row.dimension_values
            ]

            metrics = [
                value.value
                for value in row.metric_values
            ]

            rows.append({
                "dimensions": dimensions,
                "metrics": metrics
            })

        return rows

    def parse_metric_report(
        self,
        response,
        metric_names: list[str]
    ) -> list[dict[str, Any]]:

        parsed = []

        for row in response.rows:

            values = {}

            for index, metric_name in enumerate(metric_names):

                raw_value = row.metric_values[index].value

                try:
                    value = float(raw_value)
                except (ValueError, TypeError):
                    value = raw_value

                values[metric_name] = value

            parsed.append(values)

        return parsed

    def parse_dimension_metric_report(
        self,
        response,
        dimension_names: list[str],
        metric_names: list[str]
    ) -> list[dict[str, Any]]:

        parsed = []

        for row in response.rows:

            record = {}

            for index, name in enumerate(dimension_names):
                record[name] = row.dimension_values[index].value

            for index, name in enumerate(metric_names):

                raw_value = row.metric_values[index].value

                try:
                    value = float(raw_value)
                except (ValueError, TypeError):
                    value = raw_value

                record[name] = value

            parsed.append(record)

        return parsed

    # =================================================
    # GA4 → VariantData
    # =================================================

    @staticmethod
    def _row_values(row, metric_names: list[str]) -> dict[str, float]:
        values = {}
        for index, metric_name in enumerate(metric_names):
            try:
                values[metric_name] = float(row.metric_values[index].value)
            except (ValueError, TypeError, IndexError):
                values[metric_name] = 0.0
        return values

    @staticmethod
    def values_to_variant(values: dict[str, float]) -> VariantData:
        """Map GA4 metric names onto the StandardDataset field names."""

        data = VariantData()

        data.sessions = int(values.get("sessions", 0))
        data.users = int(values.get("totalUsers", 0))
        data.new_users = int(values.get("newUsers", 0))

        # Total key events (GA4 renamed "conversions" to "keyEvents" in 2024).
        # Event counts, not users: shown for context, never tested.
        data.key_events = int(values.get("keyEvents", values.get("conversions", 0)))

        # Conversion Rate = converting users / users, a true binomial
        # proportion. GA4 gives the share of users with a key event
        # (userKeyEventRate, 0-1); multiply back to a count of users.
        user_rate = values.get("userKeyEventRate", values.get("userConversionRate"))
        data.visitors = data.users
        data.conversions = int(round(data.users * user_rate)) if user_rate is not None else 0

        data.revenue = float(values.get("totalRevenue", 0))
        data.session_duration = float(values.get("averageSessionDuration", 0))

        # GA4 returns bounceRate as a 0-1 fraction of sessions.
        data.bounces = int(round(data.sessions * float(values.get("bounceRate", 0))))

        return data

    def build_variant_data(
        self,
        response,
        metric_names: list[str]
    ) -> VariantData:
        """Convert one aggregated (dimensionless) GA4 response into VariantData."""

        if not response.rows:
            return VariantData()

        return self.values_to_variant(
            self._row_values(response.rows[0], metric_names)
        )

    # =================================================
    # GA4 → A/B VariantData
    # =================================================

    def build_variant_data_from_rows(
        self,
        response,
        variant_a_label: str,
        variant_b_label: str,
        metric_names: list[str]
    ) -> tuple[VariantData, VariantData]:
        """
        Convert a GA4 report split by one variant dimension into
        Variant A and Variant B. Returns (None, None) entries for a
        variant label that has no matching row, so callers can tell
        "missing" apart from "zero traffic".
        """

        found = {}
        for row in response.rows:
            if not row.dimension_values:
                continue
            found[row.dimension_values[0].value.strip()] = self.values_to_variant(
                self._row_values(row, metric_names)
            )

        return found.get(variant_a_label.strip()), found.get(variant_b_label.strip())
