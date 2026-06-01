"""MCP Server — Model Context Protocol integration for AI agents."""

from __future__ import annotations

import json
import sys
from typing import Any

from tokenlens.models import Provider
from tokenlens.providers import (
    calculate_cost,
    get_all_models,
    get_all_providers,
    get_min_quality_score,
    get_model,
    infer_required_capabilities,
    suggest_alternatives,
    suggest_model_for_task,
)

# ── Tool handlers ────────────────────────────────────────────────────


def handle_suggest_model(
    task: str, provider: str | None = None, max_cost_per_million_tokens: float | None = None
) -> dict[str, Any]:
    """Suggest the cheapest capable model for a task."""
    prov = Provider(provider) if provider else None
    suggestion = suggest_model_for_task(
        task, provider=prov, max_cost_per_million=max_cost_per_million_tokens
    )

    if not suggestion:
        return {"error": "No model found matching the inferred capabilities for this task."}

    alts = suggest_alternatives(
        suggestion.model.id, suggestion.model.provider, suggestion.inferred_capabilities
    )

    rec_quality = get_min_quality_score(
        suggestion.model.provider, suggestion.model.id, suggestion.inferred_capabilities
    )

    return {
        "recommended": {
            "provider": suggestion.model.provider.value,
            "model": suggestion.model.id,
            "name": suggestion.model.name,
            "inputCostPerMillion": suggestion.model.input_cost_per_million,
            "outputCostPerMillion": suggestion.model.output_cost_per_million,
            "capabilities": [c.value for c in suggestion.model.capabilities],
            **({"qualityScore": rec_quality} if rec_quality is not None else {}),
        },
        "alternatives": [
            {
                "provider": a.model.provider.value,
                "model": a.model.id,
                "name": a.model.name,
                "outputCostPerMillion": a.model.output_cost_per_million,
                "savingsPercent": a.savings_percent,
                **({"qualityScore": a.quality_score} if a.quality_score is not None else {}),
            }
            for a in alts
        ],
        "inferredCapabilities": [c.value for c in suggestion.inferred_capabilities],
        "reasoning": suggestion.reasoning,
    }


def handle_estimate_cost(
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    requests_per_day: int | None = None,
    use_batch: bool = False,
    use_cache: bool = False,
) -> dict[str, Any]:
    """Estimate cost for an LLM API call."""
    try:
        prov = Provider(provider)
    except ValueError:
        return {
            "error": f"Unknown provider '{provider}'. Valid: {[p.value for p in get_all_providers()]}"
        }

    pricing = get_model(prov, model)
    if not pricing:
        return {"error": f"Unknown model '{model}' for provider '{provider}'."}

    cost = calculate_cost(
        pricing,
        input_tokens,
        output_tokens,
        cached_input_tokens=input_tokens if use_cache else 0,
        use_batch=use_batch,
    )
    monthly = cost * requests_per_day * 30 if requests_per_day else None

    return {
        "provider": provider,
        "model": pricing.id,
        "modelName": pricing.name,
        "inputTokens": input_tokens,
        "outputTokens": output_tokens,
        "costPerCall": cost,
        "monthlyCost": monthly,
        "requestsPerDay": requests_per_day,
        "pricing": {
            "inputCostPerMillion": pricing.input_cost_per_million,
            "outputCostPerMillion": pricing.output_cost_per_million,
        },
    }


def handle_audit(directory: str, volume: int = 1000) -> dict[str, Any]:
    """Scan directory and return cost estimates with recommendations."""
    from tokenlens.config import load_config
    from tokenlens.estimator import build_estimate_rows
    from tokenlens.recommender import detect_smart_alternatives
    from tokenlens.scanner import scan_directory

    config = load_config()
    results = scan_directory(directory, config.ignore)
    rows, unknown_models = build_estimate_rows(results, config, volume, False, None, None)
    total = sum(r.monthly_cost for r in rows)

    # Get recommendations
    findings = detect_smart_alternatives(results, volume)
    recommendations = [
        {
            "file": f.file,
            "line": f.line,
            "currentProvider": f.current_provider.value,
            "currentModel": f.current_model,
            "suggestedProvider": f.suggested_provider.value,
            "suggestedModel": f.suggested_model,
            "reasoning": f.reasoning,
            "savingsPercent": round((f.monthly_savings / f.current_monthly_cost) * 100)
            if f.current_monthly_cost > 0
            else 0,
        }
        for f in findings
    ]

    return {
        "directory": directory,
        "volume": volume,
        "totalMonthlyCost": total,
        "callSites": len(rows),
        "unknownModels": list(unknown_models),
        "recommendations": recommendations,
    }


def handle_apply_recommendations(
    directory: str,
    volume: int = 1000,
    dry_run: bool = False,
    recommendations: list[dict] | None = None,
) -> dict[str, Any]:
    """Apply model swap recommendations to source files."""
    from tokenlens.fixer import apply_recommendations
    from tokenlens.models import ModelSwap

    if recommendations:
        swaps = [
            ModelSwap(
                file=r["file"],
                line=r["line"],
                current_model=r["currentModel"],
                suggested_model=r["suggestedModel"],
            )
            for r in recommendations
        ]
    else:
        # Auto-detect from audit
        audit_result = handle_audit(directory, volume)
        swaps = [
            ModelSwap(
                file=r["file"],
                line=r["line"],
                current_model=r["currentModel"],
                suggested_model=r["suggestedModel"],
            )
            for r in audit_result.get("recommendations", [])
        ]

    result = apply_recommendations(swaps, directory, dry_run)
    return result.model_dump()


# ── MCP Server (stdio JSON-RPC) ─────────────────────────────────────

TOOLS = {
    "suggest_model": {
        "description": "Suggest the cheapest LLM model capable of handling a given task.",
        "handler": handle_suggest_model,
    },
    "estimate_cost": {
        "description": "Estimate the cost of an LLM API call.",
        "handler": handle_estimate_cost,
    },
    "audit": {
        "description": "Scan a directory for LLM API calls and suggest cheaper models.",
        "handler": handle_audit,
    },
    "apply_recommendations": {
        "description": "Apply model swap recommendations to source files.",
        "handler": handle_apply_recommendations,
    },
}


def run_server() -> None:
    """Run MCP server on stdio (JSON-RPC)."""
    sys.stderr.write("TokenLens MCP server running on stdio\n")

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
            method = request.get("method", "")
            params = request.get("params", {})
            req_id = request.get("id")

            if method == "tools/list":
                result = [
                    {"name": name, "description": info["description"]}
                    for name, info in TOOLS.items()
                ]
            elif method == "tools/call":
                tool_name = params.get("name", "")
                tool_args = params.get("arguments", {})
                if tool_name in TOOLS:
                    result = TOOLS[tool_name]["handler"](**tool_args)
                else:
                    result = {"error": f"Unknown tool: {tool_name}"}
            else:
                result = {"error": f"Unknown method: {method}"}

            response = {"jsonrpc": "2.0", "id": req_id, "result": result}
        except Exception as e:
            response = {"jsonrpc": "2.0", "id": None, "error": {"message": str(e)}}

        sys.stdout.write(json.dumps(response) + "\n")
        sys.stdout.flush()
