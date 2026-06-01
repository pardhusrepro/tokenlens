"""CLI integration tests using Typer CliRunner."""

from __future__ import annotations

import json
import os
from typing import TYPE_CHECKING

from typer.testing import CliRunner

from tokenlens.cli import app

if TYPE_CHECKING:
    from pathlib import Path

runner = CliRunner()


def _create_sample_file(tmp_path: Path) -> Path:
    """Create a sample file with an LLM API call."""
    f = tmp_path / "app.py"
    f.write_text(
        "from openai import OpenAI\n"
        "client = OpenAI()\n"
        "response = client.chat.completions.create(\n"
        '    model="gpt-4o",\n'
        '    messages=[{"role": "user", "content": "Hello"}],\n'
        "    max_tokens=100,\n"
        ")\n"
    )
    return f


class TestEstimate:
    def test_estimate_empty_dir(self, tmp_path: Path) -> None:
        result = runner.invoke(app, ["estimate", str(tmp_path)])
        assert result.exit_code == 0
        assert "No LLM API calls" in result.output

    def test_estimate_finds_calls(self, tmp_path: Path) -> None:
        _create_sample_file(tmp_path)
        result = runner.invoke(app, ["estimate", str(tmp_path)])
        assert result.exit_code == 0
        assert "gpt-4o" in result.output

    def test_estimate_json_format(self, tmp_path: Path) -> None:
        _create_sample_file(tmp_path)
        result = runner.invoke(app, ["estimate", str(tmp_path), "--format", "json"])
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "total_monthly_cost" in data
        assert len(data["rows"]) > 0

    def test_estimate_with_volume(self, tmp_path: Path) -> None:
        _create_sample_file(tmp_path)
        result = runner.invoke(app, ["estimate", str(tmp_path), "--volume", "5000"])
        assert result.exit_code == 0
        assert "gpt-4o" in result.output


class TestCheck:
    def test_check_passes_no_calls(self, tmp_path: Path) -> None:
        result = runner.invoke(app, ["check", str(tmp_path)])
        assert result.exit_code == 0
        assert "No LLM API calls" in result.output

    def test_check_passes_within_budget(self, tmp_path: Path) -> None:
        _create_sample_file(tmp_path)
        result = runner.invoke(app, ["check", str(tmp_path), "--max-monthly-cost", "99999"])
        assert result.exit_code == 0

    def test_check_fails_over_budget(self, tmp_path: Path) -> None:
        _create_sample_file(tmp_path)
        result = runner.invoke(app, ["check", str(tmp_path), "--max-monthly-cost", "0.0001"])
        assert result.exit_code == 1
        assert "failed" in result.output.lower()

    def test_check_json_format(self, tmp_path: Path) -> None:
        _create_sample_file(tmp_path)
        result = runner.invoke(
            app, ["check", str(tmp_path), "--format", "json", "--max-monthly-cost", "99999"]
        )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["passed"] is True


class TestInit:
    def test_init_creates_config(self, tmp_path: Path) -> None:
        os.chdir(tmp_path)
        # Create a git repo
        os.system(f"git init -q {tmp_path}")
        result = runner.invoke(app, ["init", "--no-hooks"])
        assert result.exit_code == 0
        assert (tmp_path / "tokenlens.config.json").exists()

    def test_init_skips_existing_config(self, tmp_path: Path) -> None:
        os.chdir(tmp_path)
        (tmp_path / "tokenlens.config.json").write_text("{}")
        result = runner.invoke(app, ["init", "--no-hooks"])
        assert result.exit_code == 0
        assert "already exists" in result.output


class TestAudit:
    def test_audit_empty_dir(self, tmp_path: Path) -> None:
        result = runner.invoke(app, ["audit", str(tmp_path)])
        assert result.exit_code == 0
        assert "No LLM API calls" in result.output

    def test_audit_finds_opportunities(self, tmp_path: Path) -> None:
        _create_sample_file(tmp_path)
        result = runner.invoke(app, ["audit", str(tmp_path)])
        assert result.exit_code == 0
        # Should find alternatives or report no opportunities


class TestPrice:
    def test_price_list_all(self) -> None:
        result = runner.invoke(app, ["price", "--list-all"])
        assert result.exit_code == 0
        assert "anthropic" in result.output

    def test_price_lookup(self) -> None:
        result = runner.invoke(app, ["price", "openai", "gpt-4o"])
        assert result.exit_code == 0
        assert "gpt-4o" in result.output

    def test_price_unknown_model(self) -> None:
        result = runner.invoke(app, ["price", "openai", "nonexistent-model"])
        assert result.exit_code == 1

    def test_price_with_tokens(self) -> None:
        result = runner.invoke(
            app, ["price", "openai", "gpt-4o", "--input-tokens", "1000", "--output-tokens", "500"]
        )
        assert result.exit_code == 0
        assert "$" in result.output


class TestUpdatePricing:
    def test_shows_status(self) -> None:
        result = runner.invoke(app, ["update-pricing"])
        assert result.exit_code == 0
        assert "anthropic" in result.output
        assert "openai" in result.output


class TestFix:
    def test_fix_empty_dir(self, tmp_path: Path) -> None:
        result = runner.invoke(app, ["fix", str(tmp_path)])
        assert result.exit_code == 0
        assert "No LLM API calls" in result.output

    def test_fix_dry_run(self, tmp_path: Path) -> None:
        _create_sample_file(tmp_path)
        result = runner.invoke(app, ["fix", str(tmp_path), "--dry-run"])
        assert result.exit_code == 0


class TestUpdatePricingStatic:
    def test_update_pricing_static(self) -> None:
        """Invoking update-pricing without --dynamic shows status table."""
        result = runner.invoke(app, ["update-pricing"])
        assert result.exit_code == 0
        assert "Provider" in result.output
        assert "Models" in result.output


class TestUpdatePricingDynamic:
    def test_update_pricing_dynamic_dry_run(self, monkeypatch) -> None:
        """--dynamic --dry-run fetches prices and reports without writing."""

        class _FakeResponse:
            def json(self):
                return {
                    "gpt-4o": {
                        "input_cost_per_token": 0.000099,
                        "output_cost_per_token": 0.000099,
                        "max_input_tokens": 128000,
                        "max_output_tokens": 16384,
                    }
                }

            def raise_for_status(self):
                pass

        monkeypatch.setattr("tokenlens.pricing_sync.httpx.get", lambda *a, **kw: _FakeResponse())
        result = runner.invoke(app, ["update-pricing", "--dynamic", "--dry-run"])
        assert result.exit_code == 0
