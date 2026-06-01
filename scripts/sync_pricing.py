#!/usr/bin/env python3
"""
Sync pricing data from LiteLLM's community-maintained database.

Source: https://github.com/BerriAI/litellm/blob/main/model_prices_and_context_window.json

LiteLLM has 100+ contributors watching pricing pages. We source from them
rather than maintaining our own scraper.

Usage:
    python scripts/sync_pricing.py                    # Sync all providers
    python scripts/sync_pricing.py --provider openai  # Sync one provider
    python scripts/sync_pricing.py --dry-run          # Show changes without writing
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

LITELLM_URL = "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"
PROVIDERS_DIR = Path(__file__).parent.parent / "src" / "tokenlens" / "providers" / "data"

# Map LiteLLM provider names to our provider IDs
PROVIDER_MAP = {
    "anthropic": "anthropic",
    "openai": "openai",
    "vertex_ai-language-models": "google",
    "gemini": "google",
    "xai": "xai",
    "perplexity": "perplexity",
}

# Models we track — LiteLLM key prefix → our model ID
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


def fetch_litellm_prices() -> dict:
    """Fetch the LiteLLM pricing JSON."""
    print(f"Fetching LiteLLM pricing from {LITELLM_URL}...")
    resp = httpx.get(LITELLM_URL, timeout=30, follow_redirects=True)
    resp.raise_for_status()
    return resp.json()


def find_litellm_entry(prices: dict, key: str) -> dict | None:
    """Find a model entry in LiteLLM data by key."""
    if key in prices:
        return prices[key]
    # Try with provider prefix
    for full_key, entry in prices.items():
        if full_key.endswith(f"/{key}") or full_key == key:
            return entry
    return None


def update_provider_file(provider: str, prices: dict, dry_run: bool) -> int:
    """Update a single provider JSON file. Returns number of changes."""
    file_path = PROVIDERS_DIR / f"{provider}.json"
    if not file_path.exists():
        print(f"  ⚠ {file_path} not found, skipping")
        return 0

    data = json.loads(file_path.read_text())
    models = data.get("models", [])
    tracked = TRACKED_MODELS.get(provider, {})
    changes = 0

    for litellm_key, our_id in tracked.items():
        entry = find_litellm_entry(prices, litellm_key)
        if not entry:
            continue

        # Find our model in the JSON
        our_model = next((m for m in models if m["id"] == our_id), None)
        if not our_model:
            continue

        # Convert per-token to per-million
        new_input = round((entry.get("input_cost_per_token", 0) or 0) * 1_000_000, 2)
        new_output = round((entry.get("output_cost_per_token", 0) or 0) * 1_000_000, 2)

        if new_input == 0 and new_output == 0:
            continue

        old_input = our_model.get("input_cost_per_million", 0)
        old_output = our_model.get("output_cost_per_million", 0)

        if new_input != old_input or new_output != old_output:
            print(f"  {our_id}: input ${old_input} → ${new_input}, output ${old_output} → ${new_output}")
            our_model["input_cost_per_million"] = new_input
            our_model["output_cost_per_million"] = new_output
            changes += 1

        # Update context window if available
        if entry.get("max_input_tokens"):
            new_ctx = entry["max_input_tokens"]
            if new_ctx != our_model.get("context_window"):
                our_model["context_window"] = new_ctx

        if entry.get("max_output_tokens") or entry.get("max_tokens"):
            new_max = entry.get("max_output_tokens") or entry.get("max_tokens", 0)
            if new_max and new_max != our_model.get("max_output_tokens"):
                our_model["max_output_tokens"] = new_max

        # Update cache pricing
        if entry.get("cache_read_input_token_cost"):
            our_model["cache_read_input_cost_per_million"] = round(
                entry["cache_read_input_token_cost"] * 1_000_000, 2
            )
        if entry.get("cache_creation_input_token_cost"):
            our_model["cache_write_input_cost_per_million"] = round(
                entry["cache_creation_input_token_cost"] * 1_000_000, 2
            )

    if changes > 0 and not dry_run:
        from datetime import date
        data["last_updated"] = date.today().isoformat()
        data["last_verified"] = date.today().isoformat()
        file_path.write_text(json.dumps(data, indent=2) + "\n")

    return changes


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync pricing from LiteLLM")
    parser.add_argument("--provider", help="Sync only this provider")
    parser.add_argument("--dry-run", action="store_true", help="Show changes without writing")
    args = parser.parse_args()

    providers = [args.provider] if args.provider else list(TRACKED_MODELS.keys())
    prices = fetch_litellm_prices()
    print(f"Loaded {len(prices)} models from LiteLLM\n")

    total_changes = 0
    for provider in providers:
        print(f"[{provider}]")
        changes = update_provider_file(provider, prices, args.dry_run)
        if changes == 0:
            print("  No changes")
        total_changes += changes
        print()

    if args.dry_run:
        print(f"Dry run complete. {total_changes} change(s) would be applied.")
    else:
        print(f"Done. {total_changes} price(s) updated.")

    sys.exit(0)


if __name__ == "__main__":
    main()
