"""Recommender — detects cost optimization opportunities (smart alternatives, caching, batch)."""

from __future__ import annotations

from tokenlens.models import (
    BatchFinding,
    CachingFinding,
    Capability,
    Provider,
    ScanResult,
    SmartAlternativeFinding,
)
from tokenlens.providers import (
    calculate_cost,
    get_model,
    infer_required_capabilities,
    suggest_alternatives,
)

DAYS_PER_MONTH = 30


def _resolve_input_tokens(result: ScanResult, pricing: object | None) -> int:
    from tokenlens.estimator import count_message_tokens, typical_input_tokens

    if result.system_prompt or result.user_prompt:
        return count_message_tokens(
            result.provider.value, result.model or "", result.system_prompt, result.user_prompt
        )
    if pricing:
        return typical_input_tokens(pricing)  # type: ignore[arg-type]
    return 0


def _resolve_output_tokens(result: ScanResult, pricing: object | None) -> int:
    from tokenlens.estimator import typical_output_tokens

    if result.max_output_tokens:
        return result.max_output_tokens
    if pricing:
        return typical_output_tokens(pricing)  # type: ignore[arg-type]
    return 0


def _monthly_cost(model: object, input_tokens: int, output_tokens: int, volume: int) -> float:
    cost = calculate_cost(model, input_tokens, output_tokens)  # type: ignore[arg-type]
    return cost * volume * DAYS_PER_MONTH


def _infer_confidence(result: ScanResult) -> str:
    if result.system_prompt and result.user_prompt:
        return "high"
    if result.system_prompt or result.user_prompt:
        return "medium"
    return "low"


def detect_smart_alternatives(
    results: list[ScanResult], volume: int
) -> list[SmartAlternativeFinding]:
    """Find cheaper model alternatives for each call site."""
    findings: list[SmartAlternativeFinding] = []

    for result in results:
        if not result.model:
            continue
        pricing = get_model(result.provider, result.model)
        if not pricing:
            continue

        prompt_text = " ".join(filter(None, [result.system_prompt, result.user_prompt]))
        capabilities = infer_required_capabilities(prompt_text)
        confidence = _infer_confidence(result)

        alts = suggest_alternatives(
            result.model, result.provider, capabilities, confidence=confidence
        )
        if not alts:
            continue

        best = alts[0]
        if best.savings_percent < 20:
            continue

        input_tokens = _resolve_input_tokens(result, pricing)
        output_tokens = _resolve_output_tokens(result, pricing)
        current_cost = _monthly_cost(pricing, input_tokens, output_tokens, volume)
        alt_cost = _monthly_cost(best.model, input_tokens, output_tokens, volume)
        savings = current_cost - alt_cost

        if savings <= 0:
            continue

        findings.append(
            SmartAlternativeFinding(
                file=result.file_path,
                line=result.line_number,
                current_provider=result.provider,
                current_model=pricing.id,
                current_monthly_cost=current_cost,
                suggested_provider=best.model.provider,
                suggested_model=best.model.id,
                suggested_monthly_cost=alt_cost,
                monthly_savings=savings,
                required_capabilities=[Capability(c) for c in capabilities],
                confidence=confidence,  # type: ignore[arg-type]
                reasoning=best.reasoning,
                quality_score=best.quality_score,
                current_quality_score=best.current_quality_score,
            )
        )

    return findings


def detect_caching_opportunities(results: list[ScanResult], volume: int) -> list[CachingFinding]:
    """Find repeated system prompts that could benefit from caching."""
    prompt_map: dict[str, list[ScanResult]] = {}
    for r in results:
        if not r.system_prompt:
            continue
        key = r.system_prompt.strip()
        prompt_map.setdefault(key, []).append(r)

    findings: list[CachingFinding] = []
    for prompt, locs in prompt_map.items():
        if len(locs) < 2:
            continue
        first = locs[0]
        if not first.model:
            continue
        pricing = get_model(first.provider, first.model)
        if not pricing or not pricing.supports_prompt_caching:
            continue
        if pricing.cache_read_input_cost_per_million is None:
            continue

        input_tokens = _resolve_input_tokens(first, pricing)
        output_tokens = _resolve_output_tokens(first, pricing)
        standard_cost = _monthly_cost(pricing, input_tokens, output_tokens, volume)
        total_cost = standard_cost * len(locs)

        savings_ratio = (
            1 - pricing.cache_read_input_cost_per_million / pricing.input_cost_per_million
        )
        monthly_savings = total_cost * savings_ratio * 0.5

        if monthly_savings <= 0:
            continue

        display_prompt = prompt[:60] + "..." if len(prompt) > 60 else prompt
        findings.append(
            CachingFinding(
                system_prompt=display_prompt,
                locations=[{"file": r.file_path, "line": r.line_number} for r in locs],
                provider=first.provider,
                model=first.model,
                current_monthly_cost=total_cost,
                monthly_savings=monthly_savings,
            )
        )

    return findings


def detect_batch_opportunities(results: list[ScanResult], volume: int) -> list[BatchFinding]:
    """Find call sites that could use batch API pricing."""
    groups: dict[str, list[ScanResult]] = {}
    for r in results:
        if not r.model:
            continue
        key = f"{r.file_path}::{r.model}"
        groups.setdefault(key, []).append(r)

    findings: list[BatchFinding] = []
    for _key, group in groups.items():
        if len(group) < 2:
            continue
        first = group[0]
        pricing = get_model(first.provider, first.model or "")
        if not pricing or pricing.batch_input_cost_per_million is None:
            continue

        total_standard = 0.0
        total_batch = 0.0
        for r in group:
            inp = _resolve_input_tokens(r, pricing)
            out = _resolve_output_tokens(r, pricing)
            total_standard += calculate_cost(pricing, inp, out) * volume * DAYS_PER_MONTH
            total_batch += (
                calculate_cost(pricing, inp, out, use_batch=True) * volume * DAYS_PER_MONTH
            )

        savings = total_standard - total_batch
        if savings <= 0:
            continue

        findings.append(
            BatchFinding(
                file=first.file_path,
                model=first.model or "",
                provider=first.provider,
                call_count=len(group),
                current_monthly_cost=total_standard,
                monthly_savings=savings,
            )
        )

    return findings
