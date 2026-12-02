import requests
from django.conf import settings


class PrometheusService:

    @staticmethod
    def query(query):

        url = f"{settings.PROMETHEUS_URL.rstrip('/')}/api/v1/query"

        try:
            response = requests.get(
                url,
                params={"query": query},
                timeout=settings.PROMETHEUS_TIMEOUT
            )

            response.raise_for_status()

            data = response.json()

            if data.get("status") != "success":
                raise Exception(
                    data.get("error", "Prometheus query failed")
                )

            return data.get("data", {}).get("result", [])

        except requests.exceptions.RequestException as e:
            raise Exception(
                f"Prometheus connection failed: {str(e)}"
            ) from e
