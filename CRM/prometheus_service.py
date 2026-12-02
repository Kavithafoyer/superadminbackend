from concurrent.futures import ThreadPoolExecutor
import math
import re

import requests
from django.conf import settings

_PRODUCT_CODE_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_SESSION = requests.Session()


def _safe_finite(raw_value):
    try:
        value = float(raw_value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _build_rate_metrics(total, success, failed, avg_sec, p95_sec):
    """Compute rounded API request counts, success/failure rates, and latencies."""
    total_int = round(total) if total is not None else None
    if total_int is not None and total_int > 0:
        success_int = max(0, round(success)) if success is not None else 0
        failed_int = max(0, round(failed)) if failed is not None else 0
        success_rate = min(100.0, max(0.0, round((success_int / total_int) * 100, 2)))
        failure_rate = min(100.0, max(0.0, round((failed_int / total_int) * 100, 2)))
    else:
        success_int = round(success) if success is not None else None
        failed_int = round(failed) if failed is not None else None
        success_rate = None
        failure_rate = None

    return {
        "Total_API_Requests": total_int,
        "Successful_API_Requests": success_int,
        "Failed_API_Requests": failed_int,
        "Success_Rate": success_rate,
        "Failure_Rate": failure_rate,
        "Error_Rate": failure_rate,
        "Average_Response_Time_ms": round(avg_sec * 1000, 2) if avg_sec is not None else None,
        "P95_Response_Time_ms": round(p95_sec * 1000, 2) if p95_sec is not None else None,
    }


class PrometheusService:

    @staticmethod
    def query(query, timeout=None):

        url = f"{settings.PROMETHEUS_URL.rstrip('/')}/api/v1/query"

        try:
            response = _SESSION.get(
                url,
                params={"query": query},
                timeout=timeout or settings.PROMETHEUS_TIMEOUT,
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

    @classmethod
    def query_scalar(cls, query, timeout=None):
        result = cls.query(query) if timeout is None else cls.query(query, timeout=timeout)
        if not result:
            return None
        return _safe_finite(result[0].get("value", [None, None])[1])

    @classmethod
    def query_by_label(cls, query, label="product", timeout=None):
        results = cls.query(query) if timeout is None else cls.query(query, timeout=timeout)
        mapped = {}
        for item in results:
            key = item.get("metric", {}).get(label)
            if not key:
                continue
            val = _safe_finite(item.get("value", [None, None])[1])
            if val is not None:
                mapped[key] = val
        return mapped

    @classmethod
    def _query_top_routes(cls, metric_name, duration, selector=""):
        query = f"topk(10, sum by (route) (increase({metric_name}{selector}[{duration}])))"
        routes = []
        for item in cls.query(query):
            val = _safe_finite(item.get("value", [None, None])[1])
            if val is None or val <= 0:
                continue
            routes.append({
                "Route": item.get("metric", {}).get("route", "Unknown"),
                "Total_Requests": round(val),
            })
        return routes

    @classmethod
    def _safe_p95_scalar(cls, query):
        try:
            return cls.query_scalar(query)
        except Exception:
            return None

    @classmethod
    def _safe_p95_by_label(cls, query):
        try:
            return cls.query_by_label(query)
        except Exception:
            return {}

    @classmethod
    def get_api_usage_metrics(
        cls,
        duration="1h",
        product_code=None,
        include_p95=True,
        include_routes=True,
    ):
        """Fetch per-product and overall API usage metrics from Prometheus.

        Queries standardized `app_api_requests_total` (by `product`) and falls back
        to legacy `crm_api_requests_total` for `CRM` if not yet emitted under
        `app_api_requests_total`.
        """
        selector = ""
        if product_code:
            if not _PRODUCT_CODE_RE.fullmatch(product_code):
                raise ValueError("Invalid Product_Id")
            escaped = product_code.replace(".", "\\\\.")
            selector = f'{{product=~"(?i)^{escaped}$"}}'
            status_success = f'{{product=~"(?i)^{escaped}$",status=~"2.."}}'
            status_failed = f'{{product=~"(?i)^{escaped}$",status=~"4..|5.."}}'
        else:
            status_success = '{status=~"2.."}'
            status_failed = '{status=~"4..|5.."}'

        totals = cls.query_by_label(
            f"sum by (product) (increase(app_api_requests_total{selector}[{duration}]))"
        )

        products_map = {}
        top_routes = []
        overall_app_avg = None
        overall_app_p95 = None

        if totals:
            with ThreadPoolExecutor(max_workers=5) as pool:
                fut_succ = pool.submit(
                    cls.query_by_label,
                    f"sum by (product) (increase(app_api_requests_total{status_success}[{duration}]))",
                )
                fut_fail = pool.submit(
                    cls.query_by_label,
                    f"sum by (product) (increase(app_api_requests_total{status_failed}[{duration}]))",
                )
                fut_avg = pool.submit(
                    cls.query_by_label,
                    f"sum by (product) (increase(app_api_request_duration_seconds_sum{selector}[{duration}])) / "
                    f"sum by (product) (increase(app_api_request_duration_seconds_count{selector}[{duration}]))",
                )
                fut_p95 = (
                    pool.submit(
                        cls._safe_p95_by_label,
                        f"histogram_quantile(0.95, sum by (product, le) (rate(app_api_request_duration_seconds_bucket{selector}[{duration}])))",
                    )
                    if include_p95
                    else None
                )
                fut_routes = (
                    pool.submit(cls._query_top_routes, "app_api_requests_total", duration, selector)
                    if include_routes
                    else None
                )

                successes = fut_succ.result()
                failures = fut_fail.result()
                avg_latencies = fut_avg.result()
                p95_latencies = fut_p95.result() if fut_p95 else {}
                if fut_routes:
                    top_routes = fut_routes.result()

            all_keys = sorted(set(totals) | set(successes) | set(failures))
            for key in all_keys:
                metrics = _build_rate_metrics(
                    totals.get(key),
                    successes.get(key),
                    failures.get(key),
                    avg_latencies.get(key),
                    p95_latencies.get(key),
                )
                products_map[key] = {"Product_Id": key, "Metric_Source": "app_api_requests_total", **metrics}

            if len(products_map) > 1:
                overall_app_avg = cls.query_scalar(
                    f"sum(increase(app_api_request_duration_seconds_sum{selector}[{duration}])) / "
                    f"sum(increase(app_api_request_duration_seconds_count{selector}[{duration}]))"
                )
                if include_p95:
                    overall_app_p95 = cls._safe_p95_scalar(
                        f"histogram_quantile(0.95, sum by (le) (rate(app_api_request_duration_seconds_bucket{selector}[{duration}])))"
                    )

        include_legacy_crm = (not product_code or product_code.lower() == "crm") and not any(
            k.lower() == "crm" for k in products_map
        )
        legacy_crm_used = False
        if include_legacy_crm:
            crm_total = cls.query_scalar(f"sum(increase(crm_api_requests_total[{duration}]))")
            if crm_total is not None:
                legacy_crm_used = True
                with ThreadPoolExecutor(max_workers=5) as pool:
                    fut_succ = pool.submit(
                        cls.query_scalar,
                        f'sum(increase(crm_api_requests_total{{status=~"2.."}}[{duration}]))',
                    )
                    fut_fail = pool.submit(
                        cls.query_scalar,
                        f'sum(increase(crm_api_requests_total{{status=~"4..|5.."}}[{duration}]))',
                    )
                    fut_avg = pool.submit(
                        cls.query_scalar,
                        f"sum(increase(crm_api_request_duration_seconds_sum[{duration}])) / "
                        f"sum(increase(crm_api_request_duration_seconds_count[{duration}]))",
                    )
                    fut_p95 = (
                        pool.submit(
                            cls._safe_p95_scalar,
                            f"histogram_quantile(0.95, sum by (le) (rate(crm_api_request_duration_seconds_bucket[{duration}])))",
                        )
                        if include_p95
                        else None
                    )
                    fut_routes = (
                        pool.submit(cls._query_top_routes, "crm_api_requests_total", duration)
                        if include_routes
                        else None
                    )

                    crm_success = fut_succ.result()
                    crm_failed = fut_fail.result()
                    crm_avg = fut_avg.result()
                    crm_p95 = fut_p95.result() if fut_p95 else None
                    crm_routes = fut_routes.result() if fut_routes else []

                products_map["CRM"] = {
                    "Product_Id": "CRM",
                    "Metric_Source": "crm_api_requests_total",
                    **_build_rate_metrics(crm_total, crm_success, crm_failed, crm_avg, crm_p95),
                }
                if crm_routes:
                    if not top_routes:
                        top_routes = crm_routes
                    else:
                        route_totals = {}
                        for item in top_routes + crm_routes:
                            rname = item["Route"]
                            route_totals[rname] = route_totals.get(rname, 0) + item["Total_Requests"]
                        top_routes = sorted(
                            ({"Route": r, "Total_Requests": c} for r, c in route_totals.items()),
                            key=lambda x: x["Total_Requests"],
                            reverse=True,
                        )[:10]

        breakdown = sorted(
            products_map.values(),
            key=lambda x: x["Total_API_Requests"] or 0,
            reverse=True,
        )

        if len(breakdown) == 1:
            summary = {k: v for k, v in breakdown[0].items() if k not in ("Product_Id", "Metric_Source")}
        elif breakdown:
            sum_total = sum(p["Total_API_Requests"] or 0 for p in breakdown)
            sum_success = sum(p["Successful_API_Requests"] or 0 for p in breakdown)
            sum_failed = sum(p["Failed_API_Requests"] or 0 for p in breakdown)
            if legacy_crm_used:
                weighted_items = [
                    (p["Average_Response_Time_ms"], p["Total_API_Requests"])
                    for p in breakdown
                    if p["Average_Response_Time_ms"] is not None and (p["Total_API_Requests"] or 0) > 0
                ]
                w_total = sum(cnt for _, cnt in weighted_items)
                overall_avg = (
                    sum((ms / 1000.0) * cnt for ms, cnt in weighted_items) / w_total
                    if w_total > 0
                    else None
                )
                p95_vals = [p["P95_Response_Time_ms"] for p in breakdown if p["P95_Response_Time_ms"] is not None]
                overall_p95 = (max(p95_vals) / 1000.0) if p95_vals else None
            else:
                overall_avg = overall_app_avg
                overall_p95 = overall_app_p95
            summary = _build_rate_metrics(
                float(sum_total),
                float(sum_success),
                float(sum_failed),
                overall_avg,
                overall_p95,
            )
        else:
            summary = _build_rate_metrics(None, None, None, None, None)

        return {
            "summary": summary,
            "products": products_map,
            "breakdown": breakdown,
            "top_routes": top_routes,
        }
