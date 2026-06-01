"""Tests for tokenlens.estimator module."""

import pytest

from tokenlens.estimator import (
    buildEstimateRows,
    count_message_tokens,
    count_tokens,
    typicalInputTokens,
    typicalOutputTokens,
)
from tokenlens.models import (
    ModelPricing,
    Provider,
    ScanResult,
    TokenSource,
)


@pytest.fixture
def mock_pricing() -> ModelPricing:
    return ModelPricing(
        id="gpt-4o",
        name="GPT-4o",
        provider=Provider.OPENAI,
        input_cost_per_million=2.5,
        output_cost_per_million=10.0,
        context_window=128000,
        max_output_tokens=16384,
    )


@pytest.fixture
def small_context_model() -> ModelPricing:
    return ModelPricing(
        id="small-model",
        name="Small",
        provider=Provider.OPENAI,
        input_cost_per_million=1.0,
        output_cost_per_million=2.0,
        context_window=8192,
        max_output_tokens=2048,
    )


class TestCountTokens:
    def test_counts_simple_text(self):
        tokens = count_tokens("openai", "gpt-4o", "Hello, world!")
        assert tokens > 0

    def test_empty_string(self):
        assert count_tokens("openai", "gpt-4o", "") == 0

    def test_longer_text_more_tokens(self):
        short = count_tokens("openai", "gpt-4o", "Hi")
        long = count_tokens("openai", "gpt-4o", "This is a much longer sentence with many words")
        assert long > short


class TestCountMessageTokens:
    def test_system_and_user(self):
        tokens = count_message_tokens("openai", "gpt-4o", "You are helpful", "What is 2+2?")
        assert tokens > 0

    def test_system_only(self):
        tokens = count_message_tokens("openai", "gpt-4o", "You are helpful", None)
        assert tokens > 0

    def test_user_only(self):
        tokens = count_message_tokens("openai", "gpt-4o", None, "Hello")
        assert tokens > 0

    def test_both_none(self):
        assert count_message_tokens("openai", "gpt-4o", None, None) == 0


class TestTypicalInputTokens:
    def test_large_context_returns_4096(self, mock_pricing: ModelPricing):
        assert typicalInputTokens(mock_pricing) == 4096

    def test_small_context_returns_fraction(self, small_context_model: ModelPricing):
        result = typicalInputTokens(small_context_model)
        assert result == int(8192 * 0.25)


class TestTypicalOutputTokens:
    def test_returns_clamped_value(self, mock_pricing: ModelPricing):
        result = typicalOutputTokens(mock_pricing)
        assert 512 <= result <= 4096

    def test_minimum_512(self, small_context_model: ModelPricing):
        result = typicalOutputTokens(small_context_model)
        assert result >= 512


class TestBuildEstimateRows:
    def test_builds_rows_from_scan_results(self):
        results = [
            ScanResult(
                file_path="app.py",
                line_number=10,
                provider=Provider.OPENAI,
                model="gpt-4o",
                system_prompt="You are helpful",
                user_prompt="Hello",
                framework="openai-sdk",
            )
        ]
        rows, unknown = buildEstimateRows(
            results, config=None, cli_volume=1000, cli_volume_explicit=True
        )
        assert len(rows) == 1
        assert rows[0].provider == "openai"
        assert rows[0].model == "gpt-4o"
        assert rows[0].monthly_cost > 0
        assert unknown == []

    def test_unknown_model_tracked(self):
        results = [
            ScanResult(
                file_path="app.py",
                line_number=5,
                provider=Provider.OPENAI,
                model="nonexistent-model-xyz",
                framework="openai-sdk",
            )
        ]
        rows, unknown = buildEstimateRows(
            results, config=None, cli_volume=1000, cli_volume_explicit=True
        )
        assert len(rows) == 0
        assert "openai/nonexistent-model-xyz" in unknown

    def test_no_model_id_tracked(self):
        results = [
            ScanResult(
                file_path="app.py",
                line_number=5,
                provider=Provider.OPENAI,
                model=None,
                framework="openai-sdk",
            )
        ]
        rows, unknown = buildEstimateRows(
            results, config=None, cli_volume=1000, cli_volume_explicit=True
        )
        assert len(rows) == 0
        assert "openai/?" in unknown

    def test_code_source_when_prompts_present(self):
        results = [
            ScanResult(
                file_path="app.py",
                line_number=10,
                provider=Provider.OPENAI,
                model="gpt-4o",
                system_prompt="You are a coding assistant that helps with Python",
                user_prompt="Write a function",
                framework="openai-sdk",
            )
        ]
        rows, _ = buildEstimateRows(results, config=None, cli_volume=100, cli_volume_explicit=True)
        assert rows[0].input_token_source == TokenSource.CODE
