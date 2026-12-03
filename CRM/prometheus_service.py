from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
import math
import re

import requests
from django.conf import settings
from django.utils import timezone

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
        success_rate = min(100.0, max(0.0, round(((success or 0) / total) * 100, 2)))
        failure_rate = min(100.0, max(0.0, round(((failed or 0) / total) * 100, 2)))
    elif total_int == 0:
        success_int = max(0, round(success)) if success is not None else 0
        failed_int = max(0, round(failed)) if failed is not None else 0
        success_rate = None
        failure_rate = None
    else:
        success_int = round(success) if success is not None else None
        failed_int = round(failed) if failed is not None else None
        success_rate = None
        failure_rate = None

    return {
        "Total_API_Requests": total_int,
        "Successful_API_Requests": success_int,
        "Failed_API_Requests": failed_int,
        "Other_API_Requests": (
            round(max(0, total - (success or 0) - (failed or 0)))
            if total is not None else None
        ),
        "Success_Rate": success_rate,
        "Failure_Rate": failure_rate,
        "Error_Rate": failure_rate,
        "Average_Response_Time_ms": round(avg_sec * 1000, 2) if avg_sec is not None else None,
        "P95_Response_Time_ms": round(p95_sec * 1000, 2) if p95_sec is not None else None,
    }


class PrometheusService:

    @staticmethod
    def resolve_time_window(
        duration="24h",
        start_date=None,
        end_date=None,
        allowed_durations=("1h", "24h", "7d", "30d"),
    ):
        """Resolves preset duration or YYYY-MM-DD start/end dates into (window_str, eval_time, label)."""
        has_custom = bool(start_date or end_date or duration == "custom")
        if has_custom:
            if not start_date or not end_date:
                raise ValueError("Both start_date and end_date are required for custom duration")
            try:
                parsed_start = datetime.strptime(start_date, "%Y-%m-%d").date()
                parsed_end = datetime.strptime(end_date, "%Y-%m-%d").date()
            except ValueError as exc:
                raise ValueError("Invalid date format. Use YYYY-MM-DD") from exc

            if parsed_start > parsed_end:
                raise ValueError("start_date cannot be after end_date")

            now = timezone.now()
            tz = timezone.get_current_timezone()
            start_dt = timezone.make_aware(datetime.combine(parsed_start, time.min), tz)
            if start_dt > now:
                raise ValueError("start_date cannot be in the future")

            end_candidate = timezone.make_aware(datetime.combine(parsed_end, time.max), tz)
            end_dt = min(end_candidate, now)
            seconds = max(60, int((end_dt - start_dt).total_seconds()))
            return f"{seconds}s", end_dt.timestamp(), f"{start_date} to {end_date}"

        if duration not in allowed_durations:
            raise ValueError("Invalid duration")

        return duration, None, duration

    @staticmethod
    def query(query, timeout=None, eval_time=None):

        params = {"query": query}
        if eval_time is not None:
            params["time"] = eval_time

        return PrometheusService._query_api("query", params, timeout)

    @staticmethod
    def _query_api(endpoint, params, timeout=None):
        url = f"{settings.PROMETHEUS_URL.rstrip('/')}/api/v1/{endpoint}"
        try:
            response = _SESSION.get(
                url,
                params=params,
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
    def get_daily_api_requests(cls, first_end, last_end, product_code=None):
        """Return request counts keyed by the end timestamp of each complete day."""
        selector = ""
        if product_code:
            if not _PRODUCT_CODE_RE.fullmatch(product_code):
                raise ValueError("Invalid Product_Id")
            escaped = product_code.replace(".", "\\\\.")
            selector = f'{{product=~"(?i)^{escaped}$"}}'

        application_requests = f"sum by (job) (increase(app_api_requests_total{selector}[1d]))"
        requests = application_requests
        if not product_code or product_code.lower() == "crm":
            window_seconds = last_end - first_end + 86400
            legacy_requests = (
                'sum by (job) (increase(crm_api_requests_total{job!=""}[1d]) '
                'unless on (job) count by (job) '
                f'(count_over_time(app_api_requests_total[{window_seconds}s] @ {last_end})))'
            )
            requests = f"({application_requests}) or ({legacy_requests})"

        series = cls._query_api("query_range", {
            "query": f"sum({requests})",
            "start": first_end,
            "end": last_end,
            "step": 86400,
        })
        counts = {}
        for item in series:
            for timestamp, raw_value in item.get("values", []):
                value = _safe_finite(raw_value)
                if value is not None:
                    counts[timestamp] = round(value)
        return counts

    @classmethod
    def _call_query(cls, query, timeout=None, eval_time=None):
        kwargs = {}
        if timeout is not None:
            kwargs["timeout"] = timeout
        if eval_time is not None:
            kwargs["eval_time"] = eval_time
        return cls.query(query, **kwargs)

    @classmethod
    def query_scalar(cls, query, timeout=None, eval_time=None):
        result = cls._call_query(query, timeout=timeout, eval_time=eval_time)
        if not result:
            return None
        return _safe_finite(result[0].get("value", [None, None])[1])

    @classmethod
    def query_by_label(cls, query, label="product", timeout=None, eval_time=None):
        results = cls._call_query(query, timeout=timeout, eval_time=eval_time)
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
    def _query_top_routes(cls, metric_name, duration, selector="", eval_time=None):
        query = f"topk(10, sum by (route) (increase({metric_name}{selector}[{duration}])))"
        routes = []
        for item in cls._call_query(query, eval_time=eval_time):
            val = _safe_finite(item.get("value", [None, None])[1])
            if val is None or val <= 0:
                continue
            routes.append({
                "Route": item.get("metric", {}).get("route", "Unknown"),
                "Total_Requests": round(val),
            })
        return routes

    @classmethod
    def _safe_p95_scalar(cls, query, eval_time=None):
        try:
            return cls.query_scalar(query, eval_time=eval_time)
        except Exception:
            return None

    @classmethod
    def _safe_p95_by_label(cls, query, eval_time=None):
        try:
            return cls.query_by_label(query, eval_time=eval_time)
        except Exception:
            return {}

    @classmethod
    def get_api_usage_metrics(
        cls,
        duration="1h",
        product_code=None,
        include_p95=True,
        include_routes=True,
        eval_time=None,
    ):
        """Fetch per-product and overall API usage metrics from Prometheus.

        Queries standardized `app_api_requests_total` (by `product`) and falls back
        to legacy `crm_api_requests_total` for `CRM` if not yet emitted under
        `app_api_requests_total`.
        """
        if eval_time is None:
            eval_time = timezone.now().timestamp()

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
            f"sum by (product) (increase(app_api_requests_total{selector}[{duration}]))",
            eval_time=eval_time,
        )

        products_map = {}
        raw_counts = {}
        top_routes = []
        overall_app_avg = None
        overall_app_p95 = None

        if totals:
            with ThreadPoolExecutor(max_workers=5) as pool:
                fut_succ = pool.submit(
                    cls.query_by_label,
                    f"sum by (product) (increase(app_api_requests_total{status_success}[{duration}]))",
                    "product",
                    None,
                    eval_time,
                )
                fut_fail = pool.submit(
                    cls.query_by_label,
                    f"sum by (product) (increase(app_api_requests_total{status_failed}[{duration}]))",
                    "product",
                    None,
                    eval_time,
                )
                fut_avg = pool.submit(
                    cls.query_by_label,
                    f"sum by (product) (increase(app_api_request_duration_seconds_sum{selector}[{duration}])) / "
                    f"sum by (product) (increase(app_api_request_duration_seconds_count{selector}[{duration}]))",
                    "product",
                    None,
                    eval_time,
                )
                fut_p95 = (
                    pool.submit(
                        cls._safe_p95_by_label,
                        f"histogram_quantile(0.95, sum by (product, le) (rate(app_api_request_duration_seconds_bucket{selector}[{duration}])))",
                        eval_time,
                    )
                    if include_p95
                    else None
                )
                fut_routes = (
                    pool.submit(cls._query_top_routes, "app_api_requests_total", duration, selector, eval_time)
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
                counts = (totals.get(key), successes.get(key), failures.get(key))
                raw_counts[key] = counts
                metrics = _build_rate_metrics(*counts, avg_latencies.get(key), p95_latencies.get(key))
                products_map[key] = {"Product_Id": key, "Metric_Source": "app_api_requests_total", **metrics}

            if len(products_map) > 1:
                overall_app_avg = cls.query_scalar(
                    f"sum(increase(app_api_request_duration_seconds_sum{selector}[{duration}])) / "
                    f"sum(increase(app_api_request_duration_seconds_count{selector}[{duration}]))",
                    eval_time=eval_time,
                )
                if include_p95:
                    overall_app_p95 = cls._safe_p95_scalar(
                        f"histogram_quantile(0.95, sum by (le) (rate(app_api_request_duration_seconds_bucket{selector}[{duration}])))",
                        eval_time=eval_time,
                    )

        include_legacy_crm = not product_code or product_code.lower() == "crm"
        legacy_crm_used = False
        if include_legacy_crm:
            legacy_jobs = cls.query_by_label(
                f"sum by (job) (increase(crm_api_requests_total[{duration}]))",
                label="job",
                eval_time=eval_time,
            )
            unmigrated_jobs = []
            if legacy_jobs:
                app_jobs = cls.query_by_label(
                    f"count by (job) (count_over_time(app_api_requests_total[{duration}]))",
                    label="job",
                    eval_time=eval_time,
                )
                unmigrated_jobs = [j for j in legacy_jobs if j not in app_jobs]

            if unmigrated_jobs:
                job_regex = "|".join(re.escape(j) for j in unmigrated_jobs)
                job_sel = f'job=~"^({job_regex})$"'
                crm_total = cls.query_scalar(
                    f"sum(increase(crm_api_requests_total{{{job_sel}}}[{duration}]))",
                    eval_time=eval_time,
                )
            else:
                crm_total = None

            if crm_total is not None:
                legacy_crm_used = True
                with ThreadPoolExecutor(max_workers=5) as pool:
                    fut_succ = pool.submit(
                        cls.query_scalar,
                        f'sum(increase(crm_api_requests_total{{{job_sel},status=~"2.."}}[{duration}]))',
                        None,
                        eval_time,
                    )
                    fut_fail = pool.submit(
                        cls.query_scalar,
                        f'sum(increase(crm_api_requests_total{{{job_sel},status=~"4..|5.."}}[{duration}]))',
                        None,
                        eval_time,
                    )
                    fut_avg = pool.submit(
                        cls.query_scalar,
                        f"sum(increase(crm_api_request_duration_seconds_sum{{{job_sel}}}[{duration}])) / "
                        f"sum(increase(crm_api_request_duration_seconds_count{{{job_sel}}}[{duration}]))",
                        None,
                        eval_time,
                    )
                    fut_p95 = (
                        pool.submit(
                            cls._safe_p95_scalar,
                            f"histogram_quantile(0.95, sum by (le) (rate(crm_api_request_duration_seconds_bucket{{{job_sel}}}[{duration}])))",
                            eval_time,
                        )
                        if include_p95
                        else None
                    )
                    fut_routes = (
                        pool.submit(
                            cls._query_top_routes,
                            "crm_api_requests_total",
                            duration,
                            f"{{{job_sel}}}",
                            eval_time,
                        )
                        if include_routes
                        else None
                    )

                    crm_success = fut_succ.result()
                    crm_failed = fut_fail.result()
                    crm_avg = fut_avg.result()
                    crm_p95 = fut_p95.result() if fut_p95 else None
                    crm_routes = fut_routes.result() if fut_routes else []

                raw_counts["CRM"] = (crm_total, crm_success, crm_failed)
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
            sum_total, sum_success, sum_failed = (
                sum(value or 0 for value in counts)
                for counts in zip(*raw_counts.values())
            )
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
                # Per-product quantiles cannot be combined into a platform quantile.
                overall_p95 = None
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
