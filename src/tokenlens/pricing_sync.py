"""Runtime pricing sync from LiteLLM's community database."""

from __future__ import annotations

import json
from datetime import date
from importlib.resources import files
from pathlib import Path
from typing import Any

import httpx

LITELLM_URL = "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"

# Models we track per provider — LiteLLM key → our model ID
TRACKED_MODELS: dict[str, dict[str, str]] = {
    "anthropic": {
        "claude-opus-4-6": "claude-opus-4-6",
        "claude-sonnet-4-6": "claude-sonnet-4-6",
        "claude-haiku-4-5-20251001": "claude-haiku-4-5-20251001",
        "claude-3-5-haiku-20241022": "claude-3-5-haiku-20241022",
    },
    "openai": {
        "gpt-4o": "gpt-4o",
        "gpt-4o-mini": "gpt-4o-mini",
        "gpt-4.1": "gpt-4.1",
        "gpt-4.1-mini": "gpt-4.1-mini",
        "gpt-4.1-nano": "gpt-4.1-nano",
        "o3": "o3",
        "o3-mini": "o3-mini",
        "o4-mini": "o4-mini",
    },
    "google": {
        "gemini/gemini-2.5-pro": "gemini-2.5-pro",
        "gemini/gemini-2.5-flash": "gemini-2.5-flash",
        "gemini/gemini-2.0-flash": "gemini-2.0-flash",
        "gemini/gemini-2.0-flash-lite": "gemini-2.0-flash-lite",
    },
    "xai": {
        "xai/grok-3": "grok-3",
        "xai/grok-3-mini": "grok-3-mini",
    },
    "perplexity": {
        "perplexity/sonar-pro": "sonar-pro",
        "perplexity/sonar": "sonar",
    },
}


def _get_providers_dir() -> Path:
    """Get the path to the installed providers/data directory."""
    data_dir = files("tokenlens.providers") / "data"
    # importlib.resources may return a Traversable; get the actual path
    return Path(str(data_dir))


def _find_entry(prices: dict, key: str) -> dict | None:
    """Find a model in LiteLLM data."""
    if key in prices:
        return prices[key]
    for full_key in prices:
        if full_key.endswith(f"/{key}") or full_key == key:
            return prices[full_key]
    return None


def sync_pricing(
    provider: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Fetch latest pricing from LiteLLM and update local JSON files.

    Returns dict with 'total_changes' and 'changes' list.
    """
    resp = httpx.get(LITELLM_URL, timeout=30, follow_redirects=True)
    resp.raise_for_status()
    prices = resp.json()

    providers_dir = _get_providers_dir()
    providers_to_sync = [provider] if provider else list(TRACKED_MODELS.keys())
    all_changes: list[dict[str, Any]] = []

    for prov in providers_to_sync:
        tracked = TRACKED_MODELS.get(prov, {})
        file_path = providers_dir / f"{prov}.json"
        if not file_path.exists():
            continue

        data = json.loads(file_path.read_text())
        models = data.get("models", [])
        file_modified = False

        for litellm_key, our_id in tracked.items():
            entry = _find_entry(prices, litellm_key)
            if not entry:
                continue

            our_model = next((m for m in models if m["id"] == our_id), None)
            if not our_model:
                continue

            # Convert per-token → per-million
            new_input = round((entry.get("input_cost_per_token", 0) or 0) * 1_000_000, 2)
            new_output = round((entry.get("output_cost_per_token", 0) or 0) * 1_000_000, 2)

            if new_input == 0 and new_output == 0:
                continue

            old_input = our_model.get("input_cost_per_million", 0)
            old_output = our_model.get("output_cost_per_million", 0)

            if new_input != old_input:
                all_changes.append({"model": f"{prov}/{our_id}", "field": "input/M", "old": old_input, "new": new_input})
                our_model["input_cost_per_million"] = new_input
                file_modified = True

            if new_output != old_output:
                all_changes.append({"model": f"{prov}/{our_id}", "field": "output/M", "old": old_output, "new": new_output})
                our_model["output_cost_per_million"] = new_output
                file_modified = True

            # Update context/output limits
            if entry.get("max_input_tokens") and entry["max_input_tokens"] != our_model.get("context_window"):
                our_model["context_window"] = entry["max_input_tokens"]
                file_modified = True

            max_out = entry.get("max_output_tokens") or entry.get("max_tokens")
            if max_out and max_out != our_model.get("max_output_tokens"):
                our_model["max_output_tokens"] = max_out
                file_modified = True

            # Cache pricing
            if entry.get("cache_read_input_token_cost"):
                our_model["cache_read_input_cost_per_million"] = round(entry["cache_read_input_token_cost"] * 1_000_000, 2)
                file_modified = True
            if entry.get("cache_creation_input_token_cost"):
                our_model["cache_write_input_cost_per_million"] = round(entry["cache_creation_input_token_cost"] * 1_000_000, 2)
                file_modified = True

        if file_modified and not dry_run:
            data["last_updated"] = date.today().isoformat()
            data["last_verified"] = date.today().isoformat()
            file_path.write_text(json.dumps(data, indent=2) + "\n")

    return {"total_changes": len(all_changes), "changes": all_changes}
