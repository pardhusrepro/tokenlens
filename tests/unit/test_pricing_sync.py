"""Tests for tokenlens.pricing_sync module."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from tokenlens.pricing_sync import LITELLM_URL, TRACKED_MODELS, sync_pricing


class _FakeResponse:
    """Mock httpx response."""

    def __init__(self, data: dict):
        self._data = data

    def json(self) -> dict:
        return self._data

    def raise_for_status(self) -> None:
        pass


def _make_litellm_data(input_cost: float = 0.000005, output_cost: float = 0.000015) -> dict:
    """Build fake LiteLLM pricing data with known costs for gpt-4o."""
    return {
        "gpt-4o": {
            "input_cost_per_token": input_cost,
            "output_cost_per_token": output_cost,
            "max_input_tokens": 128000,
            "max_output_tokens": 16384,
        }
    }


class TestSyncPricingDryRun:
    def test_sync_pricing_dry_run_no_writes(self, monkeypatch, tmp_path):
        """dry_run=True should detect changes but not write files."""
        fake_data = _make_litellm_data(input_cost=0.000099, output_cost=0.000099)
        monkeypatch.setattr("tokenlens.pricing_sync.httpx.get", lambda *a, **kw: _FakeResponse(fake_data))

        # Mock providers dir to a temp dir with an openai.json
        provider_file = tmp_path / "openai.json"
        provider_file.write_text(json.dumps({
            "models": [{"id": "gpt-4o", "input_cost_per_million": 5.0, "output_cost_per_million": 15.0}]
        }))
        monkeypatch.setattr("tokenlens.pricing_sync._get_providers_dir", lambda: tmp_path)

        result = sync_pricing(provider="openai", dry_run=True)

        assert result["total_changes"] > 0
        # File should NOT have been modified
        data = json.loads(provider_file.read_text())
        assert data["models"][0]["input_cost_per_million"] == 5.0


class TestSyncPricingDetectsChanges:
    def test_sync_pricing_detects_changes(self, monkeypatch, tmp_path):
        """When LiteLLM prices differ from bundled, changes are detected."""
        fake_data = _make_litellm_data(input_cost=0.000010, output_cost=0.000030)
        monkeypatch.setattr("tokenlens.pricing_sync.httpx.get", lambda *a, **kw: _FakeResponse(fake_data))

        provider_file = tmp_path / "openai.json"
        provider_file.write_text(json.dumps({
            "models": [{"id": "gpt-4o", "input_cost_per_million": 5.0, "output_cost_per_million": 15.0}]
        }))
        monkeypatch.setattr("tokenlens.pricing_sync._get_providers_dir", lambda: tmp_path)

        result = sync_pricing(provider="openai", dry_run=False)

        assert result["total_changes"] > 0
        assert any(c["model"] == "openai/gpt-4o" for c in result["changes"])


class TestSyncPricingNoChanges:
    def test_sync_pricing_no_changes(self, monkeypatch, tmp_path):
        """When prices match, total_changes should be 0."""
        # 0.000005 * 1_000_000 = 5.0, 0.000015 * 1_000_000 = 15.0
        fake_data = _make_litellm_data(input_cost=0.000005, output_cost=0.000015)
        monkeypatch.setattr("tokenlens.pricing_sync.httpx.get", lambda *a, **kw: _FakeResponse(fake_data))

        provider_file = tmp_path / "openai.json"
        provider_file.write_text(json.dumps({
            "models": [{
                "id": "gpt-4o",
                "input_cost_per_million": 5.0,
                "output_cost_per_million": 15.0,
                "context_window": 128000,
                "max_output_tokens": 16384,
            }]
        }))
        monkeypatch.setattr("tokenlens.pricing_sync._get_providers_dir", lambda: tmp_path)

        result = sync_pricing(provider="openai", dry_run=False)

        assert result["total_changes"] == 0
        assert result["changes"] == []


class TestSyncPricingSingleProvider:
    def test_sync_pricing_single_provider(self, monkeypatch, tmp_path):
        """provider='openai' should only sync openai, not anthropic."""
        fake_data = {
            "gpt-4o": {
                "input_cost_per_token": 0.000099,
                "output_cost_per_token": 0.000099,
                "max_input_tokens": 128000,
                "max_output_tokens": 16384,
            },
            "claude-opus-4-6": {
                "input_cost_per_token": 0.000099,
                "output_cost_per_token": 0.000099,
                "max_input_tokens": 200000,
                "max_output_tokens": 4096,
            },
        }
        monkeypatch.setattr("tokenlens.pricing_sync.httpx.get", lambda *a, **kw: _FakeResponse(fake_data))

        # Create both provider files
        (tmp_path / "openai.json").write_text(json.dumps({
            "models": [{"id": "gpt-4o", "input_cost_per_million": 5.0, "output_cost_per_million": 15.0}]
        }))
        (tmp_path / "anthropic.json").write_text(json.dumps({
            "models": [{"id": "claude-opus-4-6", "input_cost_per_million": 15.0, "output_cost_per_million": 75.0}]
        }))
        monkeypatch.setattr("tokenlens.pricing_sync._get_providers_dir", lambda: tmp_path)

        result = sync_pricing(provider="openai", dry_run=False)

        # Only openai changes should appear
        assert all("openai/" in c["model"] for c in result["changes"])
        # Anthropic file should be unchanged
        anthropic_data = json.loads((tmp_path / "anthropic.json").read_text())
        assert anthropic_data["models"][0]["input_cost_per_million"] == 15.0
