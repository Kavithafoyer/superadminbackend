import os
import time

from django.conf import settings
from django.http import HttpResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
    multiprocess,
)

API_REQUESTS_TOTAL = Counter(
    "app_api_requests_total",
    "Total HTTP API requests handled by the product service",
    ["product", "method", "route", "status"],
)

API_REQUEST_DURATION_SECONDS = Histogram(
    "app_api_request_duration_seconds",
    "HTTP API request latency in seconds",
    ["product", "method", "route"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

_SKIP_PREFIXES = (
    "/metrics",
    "/prometheus/",
    "/health",
    "/favicon.ico",
    "/static/",
    "/media/",
)


def _get_product_code():
    return (
        getattr(settings, "PROMETHEUS_PRODUCT_CODE", None)
        or os.getenv("PROMETHEUS_PRODUCT_CODE")
        or "UNKNOWN"
    )


def _resolve_route(request):
    resolver_match = getattr(request, "resolver_match", None)
    if resolver_match and getattr(resolver_match, "route", None):
        route = resolver_match.route
        tenant_name = (getattr(resolver_match, "kwargs", None) or {}).get("tenant_name")
        if tenant_name:
            tenant_val = str(tenant_name)
            route = route.replace("<str:tenant_name>", tenant_val).replace("<tenant_name>", tenant_val)
        return route[:200]
    return "unresolved"


class ProductPrometheusMiddleware:
    """Emit standardized per-product API request counters and latency histograms."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path or "/"
        if path.startswith(_SKIP_PREFIXES):
            return self.get_response(request)

        start = time.perf_counter()
        status_code = "500"
        try:
            response = self.get_response(request)
            status_code = str(response.status_code)
            return response
        finally:
            duration = max(0.0, time.perf_counter() - start)
            product = _get_product_code()
            method = request.method or "UNKNOWN"
            route = _resolve_route(request)
            API_REQUESTS_TOTAL.labels(
                product=product,
                method=method,
                route=route,
                status=status_code,
            ).inc()
            API_REQUEST_DURATION_SECONDS.labels(
                product=product,
                method=method,
                route=route,
            ).observe(duration)


def metrics_view(request):
    """Expose Prometheus metrics in text exposition format."""
    if os.environ.get("PROMETHEUS_MULTIPROC_DIR") or os.environ.get("prometheus_multiproc_dir"):
        registry = CollectorRegistry()
        multiprocess.MultiProcessCollector(registry)
        payload = generate_latest(registry)
    else:
        payload = generate_latest()
    return HttpResponse(payload, content_type=CONTENT_TYPE_LATEST)
