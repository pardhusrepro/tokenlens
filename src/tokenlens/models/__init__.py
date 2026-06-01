"""Pydantic data models for TokenLens."""

from __future__ import annotations

from enum import Enum, StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class Provider(StrEnum):
    """Supported LLM providers."""

    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    GOOGLE = "google"
    XAI = "xai"
    PERPLEXITY = "perplexity"


class ModelTier(StrEnum):
    """Cost tier derived from output pricing."""

    BUDGET = "budget"
    MID = "mid"
    PREMIUM = "premium"


class ModelStatus(StrEnum):
    """Model availability status."""

    CURRENT = "current"
    LEGACY = "legacy"
    DEPRECATED = "deprecated"


class Capability(StrEnum):
    """Model capabilities."""

    CODE = "code"
    REASONING = "reasoning"
    GENERAL = "general"
    CREATIVE = "creative"
    VISION = "vision"
    SEARCH = "search"
    AUDIO = "audio"


class ModelPricing(BaseModel):
    """Pricing and metadata for a single model."""

    id: str
    name: str
    provider: Provider
    aliases: list[str] = Field(default_factory=list)
    status: ModelStatus = ModelStatus.CURRENT
    input_cost_per_million: float
    output_cost_per_million: float
    cache_read_input_cost_per_million: float | None = None
    cache_write_input_cost_per_million: float | None = None
    batch_input_cost_per_million: float | None = None
    batch_output_cost_per_million: float | None = None
    fast_input_cost_per_million: float | None = None
    fast_output_cost_per_million: float | None = None
    input_cost_above_200k_per_million: float | None = None
    output_cost_above_200k_per_million: float | None = None
    context_window: int
    max_output_tokens: int
    supports_vision: bool = False
    supports_tools: bool = False
    supports_prompt_caching: bool = False
    supports_reasoning: bool = False
    supports_computer_use: bool = False
    tier: ModelTier = ModelTier.MID
    capabilities: list[Capability] = Field(default_factory=list)
    knowledge_cutoff: str | None = None


class ScanResult(BaseModel):
    """A single detected LLM API call site."""

    file_path: str
    line_number: int
    provider: Provider
    model: str | None = None
    system_prompt: str | None = None
    user_prompt: str | None = None
    max_output_tokens: int | None = None
    is_dynamic: bool = False
    framework: str = ""


class TokenSource(StrEnum):
    """How token counts were determined."""

    CODE = "code"
    MODEL_LIMIT = "model_limit"
    TYPICAL = "typical"
    PRODUCTION = "production"
    CALIBRATED = "calibrated"


class EstimateRow(BaseModel):
    """Cost estimate for a single call site."""

    file: str
    line: int
    provider: str
    model: str
    input_tokens: int
    input_token_source: TokenSource
    output_tokens: int
    output_token_source: TokenSource
    cost_per_call: float
    monthly_cost: float
    system_prompt: str | None = None
    user_prompt: str | None = None


class EstimateSummary(BaseModel):
    """Summary of all cost estimates."""

    rows: list[EstimateRow]
    total_monthly_cost: float
    volume: int


class ModelCalibration(BaseModel):
    """Calibration factors for a single model."""

    input_ratio: float = Field(ge=0.001, le=100)
    output_ratio: float = Field(ge=0.001, le=100)
    sample_size: int = Field(ge=0)
    confidence: Literal["low", "medium", "high"]
    actual_avg_input: float = Field(ge=0)
    actual_avg_output: float = Field(ge=0)
    estimated_avg_input: float = Field(ge=0)
    estimated_avg_output: float = Field(ge=0)


class CalibrationData(BaseModel):
    """Stored calibration data."""

    version: Literal[1] = 1
    calibrated_at: str
    models: dict[str, ModelCalibration] = Field(default_factory=dict)


class ModelStats(BaseModel):
    """Production usage stats for a model."""

    provider: str
    model: str
    request_count: int
    avg_input_tokens: float
    avg_output_tokens: float
    p50_input_tokens: float
    p50_output_tokens: float
    avg_cost_per_request: float = 0.0
    total_cost: float = 0.0


class ProviderUsageRecord(BaseModel):
    """Usage data for a single model from a provider API."""

    model: str
    request_count: int
    total_input_tokens: int
    total_output_tokens: int
    avg_input_tokens: int
    avg_output_tokens: int


class ProviderUsageResult(BaseModel):
    """Usage data from a provider API."""

    provider: Provider
    records: list[ProviderUsageRecord]
    period_start: str
    period_end: str


TelemetryBackend = Literal["otlp", "grafana-tempo", "inferwise-cloud"]


class TelemetryConfig(BaseModel):
    """Telemetry backend configuration."""

    backend: TelemetryBackend
    endpoint: str
    headers: dict[str, str] = Field(default_factory=dict)
    api_key: str | None = None


class BudgetConfig(BaseModel):
    """Budget thresholds for enforcement."""

    warn: float | None = None
    block: float | None = None
    require_approval: float | None = None
    approvers: list[str] = Field(default_factory=list)
    max_monthly_cost: float | None = None


class OverrideConfig(BaseModel):
    """Volume override for a file pattern."""

    pattern: str
    volume: int | None = None


class TokenLensConfig(BaseModel):
    """Main configuration file schema."""

    default_volume: int | None = None
    ignore: list[str] = Field(default_factory=list)
    overrides: list[OverrideConfig] = Field(default_factory=list)
    budgets: BudgetConfig | None = None
    telemetry: TelemetryConfig | None = None
    # Deprecated fields
    api_url: str | None = None
    api_key: str | None = None


class ModelSwap(BaseModel):
    """A model swap recommendation."""

    file: str
    line: int
    current_model: str
    suggested_model: str
    monthly_savings: float = 0.0


class AppliedSwap(BaseModel):
    """A successfully applied model swap."""

    file: str
    line: int
    from_model: str
    to_model: str


class SkippedSwap(BaseModel):
    """A skipped model swap with reason."""

    file: str
    line: int
    from_model: str
    to_model: str
    reason: str


class ApplyResult(BaseModel):
    """Result of applying model swaps."""

    applied: list[AppliedSwap] = Field(default_factory=list)
    skipped: list[SkippedSwap] = Field(default_factory=list)
    total_applied: int = 0
    total_skipped: int = 0
    estimated_monthly_savings: float = 0.0


class SmartAlternativeFinding(BaseModel):
    """A smart model alternative recommendation."""

    type: Literal["smart-alternative"] = "smart-alternative"
    file: str
    line: int
    current_provider: Provider
    current_model: str
    current_monthly_cost: float
    suggested_provider: Provider
    suggested_model: str
    suggested_monthly_cost: float
    monthly_savings: float
    required_capabilities: list[Capability]
    confidence: Literal["high", "medium", "low"]
    reasoning: str
    quality_score: float | None = None
    current_quality_score: float | None = None


class CachingFinding(BaseModel):
    """A prompt caching opportunity."""

    type: Literal["caching"] = "caching"
    system_prompt: str
    locations: list[dict[str, str | int]]
    provider: Provider
    model: str
    current_monthly_cost: float
    monthly_savings: float


class BatchFinding(BaseModel):
    """A batch API opportunity."""

    type: Literal["batch"] = "batch"
    file: str
    model: str
    provider: Provider
    call_count: int
    current_monthly_cost: float
    monthly_savings: float


AuditFinding = SmartAlternativeFinding | CachingFinding | BatchFinding
