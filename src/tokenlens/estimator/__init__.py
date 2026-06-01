"""Cost estimation engine for TokenLens."""

from __future__ import annotations

import tiktoken

from tokenlens.models import (
    CalibrationData,
    EstimateRow,
    ModelPricing,
    ModelStats,
    ScanResult,
    TokenLensConfig,
    TokenSource,
)
from tokenlens.providers import calculate_cost as _calc_cost
from tokenlens.providers import get_model, get_provider_models

# ── Token counting ───────────────────────────────────────────────────

_encoding: tiktoken.Encoding | None = None


def _get_encoding() -> tiktoken.Encoding:
    global _encoding
    if _encoding is None:
        _encoding = tiktoken.get_encoding("cl100k_base")
    return _encoding


def count_tokens(provider: str, model: str, text: str) -> int:
    """Count tokens in text using cl100k_base encoding."""
    return len(_get_encoding().encode(text))


def count_message_tokens(provider: str, model: str, system: str | None, user: str | None) -> int:
    """Count tokens for a system+user message pair."""
    total = 0
    enc = _get_encoding()
    if system:
        total += len(enc.encode(system))
    if user:
        total += len(enc.encode(user))
    return total


# ── Typical token heuristics ─────────────────────────────────────────


def typicalInputTokens(pricing: ModelPricing) -> int:
    """Estimate typical input tokens for a model."""
    if pricing.context_window < 16384:
        return int(pricing.context_window * 0.25)
    return 4096


# Snake-case aliases
typical_input_tokens = typicalInputTokens


def typicalOutputTokens(pricing: ModelPricing) -> int:
    """Estimate typical output tokens for a model."""
    raw = int(pricing.max_output_tokens * 0.05)
    return max(512, min(raw, 4096))


# Snake-case aliases
typical_output_tokens = typicalOutputTokens


# ── Estimate builder ─────────────────────────────────────────────────


def calculateCost(model: ModelPricing, input_tokens: int, output_tokens: int) -> float:
    """Wrapper around providers.calculateCost."""
    return _calc_cost(model, input_tokens, output_tokens)


def buildEstimateRows(
    results: list[ScanResult],
    config: TokenLensConfig | None,
    cli_volume: int | None,
    cli_volume_explicit: bool,
    stats_map: dict[str, ModelStats] | None = None,
    calibration: CalibrationData | None = None,
) -> tuple[list[EstimateRow], list[str]]:
    """Build estimate rows from scan results.

    Returns (rows, unknown_models).
    """
    from tokenlens.config import resolveVolume

    rows: list[EstimateRow] = []
    unknown_models: list[str] = []

    for result in results:
        model_id = result.model
        if not model_id:
            unknown_models.append(f"{result.provider.value}/?")
            continue

        pricing = get_model(result.provider, model_id)
        if pricing is None:
            unknown_models.append(f"{result.provider.value}/{model_id}")
            continue

        volume = resolveVolume(config, result.file_path, cli_volume, cli_volume_explicit)

        # Determine input tokens
        input_tokens, input_source = _resolve_input_tokens(result, pricing, stats_map)
        # Determine output tokens
        output_tokens, output_source = _resolve_output_tokens(result, pricing, stats_map)

        # Apply calibration for typical/model_limit sources
        if calibration:
            key = f"{result.provider.value}/{model_id}"
            cal = calibration.models.get(key)
            if cal:
                if input_source in (TokenSource.TYPICAL, TokenSource.MODEL_LIMIT):
                    input_tokens = int(input_tokens * cal.input_ratio)
                    input_source = TokenSource.CALIBRATED
                if output_source in (TokenSource.TYPICAL, TokenSource.MODEL_LIMIT):
                    output_tokens = int(output_tokens * cal.output_ratio)
                    output_source = TokenSource.CALIBRATED

        cost_per_call = calculateCost(pricing, input_tokens, output_tokens)
        monthly_cost = cost_per_call * volume

        rows.append(
            EstimateRow(
                file=result.file_path,
                line=result.line_number,
                provider=result.provider.value,
                model=pricing.id,
                input_tokens=input_tokens,
                input_token_source=input_source,
                output_tokens=output_tokens,
                output_token_source=output_source,
                cost_per_call=cost_per_call,
                monthly_cost=monthly_cost,
                system_prompt=result.system_prompt,
                user_prompt=result.user_prompt,
            )
        )

    return rows, unknown_models


def _resolve_input_tokens(
    result: ScanResult,
    pricing: ModelPricing,
    stats_map: dict[str, ModelStats] | None,
) -> tuple[int, TokenSource]:
    """Determine input token count and source."""
    # Production stats
    if stats_map:
        key = f"{result.provider.value}/{pricing.id}"
        stats = stats_map.get(key)
        if stats:
            return int(stats.avg_input_tokens), TokenSource.PRODUCTION

    # Count from code
    if result.system_prompt or result.user_prompt:
        tokens = count_message_tokens(
            result.provider.value, pricing.id, result.system_prompt, result.user_prompt
        )
        if tokens > 0:
            return tokens, TokenSource.CODE

    # Typical heuristic
    return typicalInputTokens(pricing), TokenSource.TYPICAL


def _resolve_output_tokens(
    result: ScanResult,
    pricing: ModelPricing,
    stats_map: dict[str, ModelStats] | None,
) -> tuple[int, TokenSource]:
    """Determine output token count and source."""
    # Production stats
    if stats_map:
        key = f"{result.provider.value}/{pricing.id}"
        stats = stats_map.get(key)
        if stats:
            return int(stats.avg_output_tokens), TokenSource.PRODUCTION

    # Explicit max_output_tokens in code
    if result.max_output_tokens is not None:
        return result.max_output_tokens, TokenSource.MODEL_LIMIT

    # Typical heuristic
    return typicalOutputTokens(pricing), TokenSource.TYPICAL
