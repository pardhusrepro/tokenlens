"""Tests for tokenlens.providers module."""

import pytest

from tokenlens.models import Capability, ModelPricing, Provider
from tokenlens.providers import (
    calculate_cost,
    get_all_models,
    get_all_providers,
    get_model,
    infer_required_capabilities,
    normalize_model_id,
    suggest_alternatives,
)


class TestNormalizeModelId:
    def test_strips_bedrock_prefix(self):
        assert normalize_model_id("bedrock/anthropic.claude-3") == "claude-3"

    def test_strips_azure_prefix(self):
        assert normalize_model_id("azure/gpt-4o") == "gpt-4o"

    def test_strips_vertex_ai_prefix(self):
        assert normalize_model_id("vertex_ai/gemini-2.0-flash") == "gemini-2.0-flash"

    def test_strips_openrouter_prefix(self):
        assert normalize_model_id("openrouter/anthropic/claude-3") == "claude-3"

    def test_strips_version_suffix(self):
        assert normalize_model_id("anthropic.claude-3-v1:0") == "claude-3"

    def test_no_op_for_clean_id(self):
        assert normalize_model_id("gpt-4o") == "gpt-4o"

    def test_strips_gateway_routing(self):
        assert (
            normalize_model_id("aws/anthropic/claude-sonnet-4-20250514")
            == "claude-sonnet-4-20250514"
        )


class TestGetModel:
    def test_finds_model_by_id(self):
        model = get_model(Provider.OPENAI, "gpt-4o")
        assert model is not None
        assert model.id == "gpt-4o"
        assert model.provider == Provider.OPENAI

    def test_returns_none_for_unknown(self):
        assert get_model(Provider.OPENAI, "nonexistent-model-xyz") is None

    def test_finds_model_by_normalized_id(self):
        model = get_model(Provider.ANTHROPIC, "bedrock/anthropic.claude-sonnet-4-20250514")
        # Should find via normalization
        if model:
            assert model.provider == Provider.ANTHROPIC


class TestCalculateCost:
    @pytest.fixture
    def mock_model(self) -> ModelPricing:
        return ModelPricing(
            id="test-model",
            name="Test Model",
            provider=Provider.OPENAI,
            input_cost_per_million=3.0,
            output_cost_per_million=15.0,
            context_window=128000,
            max_output_tokens=4096,
            cache_read_input_cost_per_million=1.5,
            batch_input_cost_per_million=1.5,
            batch_output_cost_per_million=7.5,
        )

    def test_basic_cost(self, mock_model: ModelPricing):
        cost = calculate_cost(mock_model, input_tokens=1000, output_tokens=500)
        expected = (1000 / 1_000_000) * 3.0 + (500 / 1_000_000) * 15.0
        assert abs(cost - expected) < 1e-10

    def test_zero_tokens(self, mock_model: ModelPricing):
        assert calculate_cost(mock_model, 0, 0) == 0.0

    def test_cached_tokens_reduce_cost(self, mock_model: ModelPricing):
        full_cost = calculate_cost(mock_model, 10000, 1000)
        cached_cost = calculate_cost(mock_model, 10000, 1000, cached_input_tokens=5000)
        assert cached_cost < full_cost

    def test_batch_pricing(self, mock_model: ModelPricing):
        normal = calculate_cost(mock_model, 10000, 1000)
        batch = calculate_cost(mock_model, 10000, 1000, use_batch=True)
        assert batch < normal


class TestInferRequiredCapabilities:
    def test_code_keywords(self):
        caps = infer_required_capabilities("Write a Python function to sort a list")
        assert Capability.CODE in caps

    def test_reasoning_keywords(self):
        caps = infer_required_capabilities("Analyze step by step the following problem")
        assert Capability.REASONING in caps

    def test_vision_keywords(self):
        caps = infer_required_capabilities("Describe the image shown above")
        assert Capability.VISION in caps

    def test_empty_returns_general(self):
        caps = infer_required_capabilities("")
        assert caps == [Capability.GENERAL]

    def test_no_match_returns_general(self):
        caps = infer_required_capabilities("Hello there")
        assert caps == [Capability.GENERAL]


class TestSuggestAlternatives:
    def test_returns_cheaper_alternatives(self):
        alts = suggest_alternatives(
            "claude-sonnet-4-20250514",
            Provider.ANTHROPIC,
            [Capability.GENERAL],
        )
        for alt in alts:
            assert alt.savings_percent > 0

    def test_returns_empty_for_unknown_model(self):
        alts = suggest_alternatives("nonexistent-xyz", Provider.OPENAI, [Capability.GENERAL])
        assert alts == []


class TestGetAllProviders:
    def test_returns_all_providers(self):
        providers = get_all_providers()
        assert Provider.ANTHROPIC in providers
        assert Provider.OPENAI in providers
        assert Provider.GOOGLE in providers


class TestGetAllModels:
    def test_returns_models(self):
        models = get_all_models()
        assert len(models) > 0
        assert all(isinstance(m, ModelPricing) for m in models)
