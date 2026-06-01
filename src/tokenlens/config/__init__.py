"""Configuration loading and volume resolution for TokenLens."""

from __future__ import annotations

import json
import os
from fnmatch import fnmatch
from pathlib import Path

from tokenlens.models import (
    BudgetConfig,
    OverrideConfig,
    TelemetryConfig,
    TokenLensConfig,
)

CONFIG_FILENAME = "tokenlens.config.json"

_VOLUME_NAMES: dict[str, int] = {
    "low": 100,
    "medium": 1000,
    "high": 10000,
}


def parseVolume(value: str) -> int | None:
    """Parse a volume string (name or integer)."""
    lower = value.strip().lower()
    if lower in _VOLUME_NAMES:
        return _VOLUME_NAMES[lower]
    try:
        return int(value)
    except ValueError:
        return None


def getEnvVolume() -> int | None:
    """Read volume from TOKENLENS_VOLUME env var."""
    val = os.environ.get("TOKENLENS_VOLUME")
    if val:
        return parseVolume(val)
    return None


def _find_config_file(start: Path | None = None) -> Path | None:
    """Walk up from start directory looking for config file."""
    current = start or Path.cwd()
    current = current.resolve()
    while True:
        candidate = current / CONFIG_FILENAME
        if candidate.is_file():
            return candidate
        parent = current.parent
        if parent == current:
            break
        current = parent
    return None


def load_config(path: str | None = None) -> TokenLensConfig | None:
    """Load config from explicit path, env var, or by walking up from CWD."""
    config_path: Path | None = None

    if path:
        config_path = Path(path)
    else:
        env_path = os.environ.get("TOKENLENS_CONFIG")
        config_path = Path(env_path) if env_path else _find_config_file()

    if config_path is None or not config_path.is_file():
        return None

    raw = json.loads(config_path.read_text("utf-8"))
    return _parse_config(raw)


def _parse_config(raw: dict) -> TokenLensConfig:
    """Parse raw JSON dict into TokenLensConfig, handling deprecated fields."""
    overrides = [
        OverrideConfig(pattern=o["pattern"], volume=o.get("volume"))
        for o in raw.get("overrides", [])
    ]

    budgets: BudgetConfig | None = None
    if "budgets" in raw:
        b = raw["budgets"]
        budgets = BudgetConfig(
            warn=b.get("warn"),
            block=b.get("block"),
            require_approval=b.get("requireApproval"),
            approvers=b.get("approvers", []),
            max_monthly_cost=b.get("maxMonthlyCost"),
        )

    telemetry: TelemetryConfig | None = None
    if "telemetry" in raw:
        t = raw["telemetry"]
        telemetry = TelemetryConfig(
            backend=t["backend"],
            endpoint=t["endpoint"],
            headers=t.get("headers", {}),
            api_key=t.get("apiKey"),
        )
    elif raw.get("apiUrl") or raw.get("apiKey"):
        # Deprecated: map apiUrl/apiKey to inferwise-cloud backend
        telemetry = TelemetryConfig(
            backend="inferwise-cloud",
            endpoint=raw.get("apiUrl", ""),
            api_key=raw.get("apiKey"),
        )

    return TokenLensConfig(
        default_volume=raw.get("defaultVolume"),
        ignore=raw.get("ignore", []),
        overrides=overrides,
        budgets=budgets,
        telemetry=telemetry,
        api_url=raw.get("apiUrl"),
        api_key=raw.get("apiKey"),
    )


def resolveVolume(
    config: TokenLensConfig | None,
    file_path: str,
    cli_volume: int | None,
    cli_volume_explicit: bool,
) -> int:
    """Resolve effective volume for a file path.

    Priority: CLI explicit > override match > env > config default > 1000.
    """
    if cli_volume_explicit and cli_volume is not None:
        return cli_volume

    # Check overrides
    if config and config.overrides:
        for override in config.overrides:
            if fnmatch(file_path, override.pattern) and override.volume is not None:
                return override.volume

    # Env var
    env_vol = getEnvVolume()
    if env_vol is not None:
        return env_vol

    # Config default
    if config and config.default_volume is not None:
        return config.default_volume

    # CLI non-explicit (fallback)
    if cli_volume is not None:
        return cli_volume

    return 1000
