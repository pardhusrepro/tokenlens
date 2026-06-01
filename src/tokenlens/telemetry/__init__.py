"""Telemetry module — fetches production model usage stats from observability backends."""

from __future__ import annotations

import httpx

from tokenlens.models import ModelStats, TelemetryConfig


def fetch_production_stats(
    config: TelemetryConfig,
    days: int = 30,
) -> dict[str, ModelStats] | None:
    """Fetch model usage stats from the configured backend."""
    handlers = {
        "grafana-tempo": _fetch_grafana_tempo,
        "otlp": _fetch_otlp,
        "inferwise-cloud": _fetch_inferwise,
    }
    handler = handlers.get(config.backend)
    if handler is None:
        return None
    return handler(config, days)


def _headers(config: TelemetryConfig) -> dict[str, str]:
    h: dict[str, str] = {}
    if config.api_key:
        h["Authorization"] = f"Bearer {config.api_key}"
    return h


def _fetch_grafana_tempo(config: TelemetryConfig, days: int) -> dict[str, ModelStats] | None:
    try:
        r = httpx.get(
            f"{config.endpoint}/api/search",
            params={
                "tags": "span.kind=client,gen_ai.system=openai",
                "limit": 1000,
                "start": f"{days}d",
            },
            headers=_headers(config),
            timeout=30,
        )
        r.raise_for_status()
        return _parse_traces(r.json())
    except httpx.HTTPError:
        return None


def _fetch_otlp(config: TelemetryConfig, days: int) -> dict[str, ModelStats] | None:
    query = f"sum by (model) (increase(gen_ai_client_token_usage{{}}[{days}d]))"
    try:
        r = httpx.get(
            f"{config.endpoint}/api/v1/query",
            params={"query": query},
            headers=_headers(config),
            timeout=30,
        )
        r.raise_for_status()
        results: dict[str, ModelStats] = {}
        for item in r.json().get("data", {}).get("result", []):
            model = item["metric"].get("model", "unknown")
            val = float(item["value"][1])
            results[model] = ModelStats(total_tokens=int(val))
        return results
    except httpx.HTTPError:
        return None


def _fetch_inferwise(config: TelemetryConfig, days: int) -> dict[str, ModelStats] | None:
    try:
        r = httpx.get(
            f"{config.endpoint}/v1/stats",
            params={"days": days},
            headers=_headers(config),
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        return {k: ModelStats(**v) for k, v in data.get("models", {}).items()}
    except httpx.HTTPError:
        return None


def _parse_traces(data: dict) -> dict[str, ModelStats]:
    results: dict[str, ModelStats] = {}
    for trace in data.get("traces", []):
        model = trace.get("rootServiceName", "unknown")
        if model not in results:
            results[model] = ModelStats(total_tokens=0)
    return results
