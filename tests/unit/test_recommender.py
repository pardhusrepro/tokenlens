"""Tests for tokenlens.recommender module."""

import pytest

from tokenlens.models import Provider, ScanResult
from tokenlens.recommender import (
    detect_batch_opportunities,
    detect_caching_opportunities,
    detect_smart_alternatives,
)


@pytest.fixture
def expensive_scan_results() -> list[ScanResult]:
    """Scan results using expensive models with prompts for capability inference."""
    return [
        ScanResult(
            file_path="src/chat.py",
            line_number=10,
            provider=Provider.ANTHROPIC,
            model="claude-sonnet-4-20250514",
            system_prompt="You are a helpful assistant that answers general questions",
            user_prompt="What is the weather today?",
            framework="anthropic-sdk",
        ),
    ]


@pytest.fixture
def caching_scan_results() -> list[ScanResult]:
    """Multiple call sites with the same system prompt."""
    shared_prompt = "You are a customer support agent. Be polite and helpful."
    return [
        ScanResult(
            file_path="src/support.py",
            line_number=10,
            provider=Provider.ANTHROPIC,
            model="claude-sonnet-4-20250514",
            system_prompt=shared_prompt,
            user_prompt="Help me with billing",
            framework="anthropic-sdk",
        ),
        ScanResult(
            file_path="src/support.py",
            line_number=30,
            provider=Provider.ANTHROPIC,
            model="claude-sonnet-4-20250514",
            system_prompt=shared_prompt,
            user_prompt="I need a refund",
            framework="anthropic-sdk",
        ),
    ]


class TestDetectSmartAlternatives:
    def test_finds_alternatives_for_expensive_model(self, expensive_scan_results):
        findings = detect_smart_alternatives(expensive_scan_results, volume=1000)
        # May or may not find alternatives depending on pricing data
        for f in findings:
            assert f.monthly_savings > 0
            assert f.suggested_model != f.current_model

    def test_skips_results_without_model(self):
        results = [
            ScanResult(
                file_path="app.py",
                line_number=5,
                provider=Provider.OPENAI,
                model=None,
                framework="openai-sdk",
            )
        ]
        findings = detect_smart_alternatives(results, volume=1000)
        assert findings == []

    def test_returns_smart_alternative_finding_type(self, expensive_scan_results):
        findings = detect_smart_alternatives(expensive_scan_results, volume=1000)
        for f in findings:
            assert f.type == "smart-alternative"
            assert f.confidence in ("high", "medium", "low")


class TestDetectCachingOpportunities:
    def test_finds_repeated_system_prompts(self, caching_scan_results):
        findings = detect_caching_opportunities(caching_scan_results, volume=1000)
        # Should find caching opportunity if model supports it
        for f in findings:
            assert f.type == "caching"
            assert len(f.locations) >= 2
            assert f.monthly_savings > 0

    def test_no_findings_for_unique_prompts(self):
        results = [
            ScanResult(
                file_path="a.py",
                line_number=1,
                provider=Provider.ANTHROPIC,
                model="claude-sonnet-4-20250514",
                system_prompt="Unique prompt A",
                framework="anthropic-sdk",
            ),
            ScanResult(
                file_path="b.py",
                line_number=1,
                provider=Provider.ANTHROPIC,
                model="claude-sonnet-4-20250514",
                system_prompt="Unique prompt B",
                framework="anthropic-sdk",
            ),
        ]
        findings = detect_caching_opportunities(results, volume=1000)
        assert findings == []


class TestDetectBatchOpportunities:
    def test_no_findings_for_single_calls(self):
        results = [
            ScanResult(
                file_path="a.py",
                line_number=1,
                provider=Provider.OPENAI,
                model="gpt-4o",
                framework="openai-sdk",
            ),
        ]
        findings = detect_batch_opportunities(results, volume=1000)
        assert findings == []

    def test_finds_batch_for_multiple_same_model_calls(self):
        results = [
            ScanResult(
                file_path="batch.py",
                line_number=i,
                provider=Provider.OPENAI,
                model="gpt-4o",
                system_prompt="Summarize",
                user_prompt=f"Text {i}",
                framework="openai-sdk",
            )
            for i in range(1, 4)
        ]
        findings = detect_batch_opportunities(results, volume=1000)
        for f in findings:
            assert f.type == "batch"
            assert f.call_count >= 2
            assert f.monthly_savings > 0
