"""Calibration — fetch real usage data and compute correction factors."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timezone
from pathlib import Path
from typing import Any

from tokenlens.models import CalibrationData, ModelCalibration, Provider

CALIBRATION_DIR = ".tokenlens"
CALIBRATION_FILE = "calibration.json"


def _calibration_path(project_root: str) -> Path:
    return Path(project_root).resolve() / CALIBRATION_DIR / CALIBRATION_FILE


def load_calibration(project_root: str | None = None) -> CalibrationData | None:
    """Load calibration data from .tokenlens/calibration.json."""
    path = _calibration_path(project_root or os.getcwd())
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text())
        return CalibrationData.model_validate(raw)
    except Exception:
        return None


def save_calibration(data: CalibrationData, project_root: str | None = None) -> str:
    """Save calibration data. Returns file path."""
    path = _calibration_path(project_root or os.getcwd())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data.model_dump(), indent=2))
    return str(path)


def compute_confidence(sample_size: int) -> str:
    """Derive confidence from sample size."""
    if sample_size >= 1000:
        return "high"
    if sample_size >= 100:
        return "medium"
    return "low"


def fetch_and_calibrate(
    scan_path: str,
    provider: str | None = None,
    days: int = 30,
    dry_run: bool = False,
    config_path: str | None = None,
) -> dict[str, Any]:
    """Fetch usage data from provider APIs and compute calibration factors."""
    from tokenlens.calibration.providers import fetch_all_usage
    from tokenlens.config import load_config
    from tokenlens.estimator import buildEstimateRows, typical_input_tokens, typical_output_tokens
    from tokenlens.providers import get_model
    from tokenlens.scanner import scan_directory

    cfg = load_config(config_path)
    results = scan_directory(scan_path, cfg.ignore if cfg else [])

    if not results:
        return {"error": "No LLM API calls found to calibrate."}

    # Get estimated averages per model
    estimates: dict[str, dict[str, float]] = {}
    for r in results:
        if not r.model:
            continue
        key = f"{r.provider.value}/{r.model}"
        if key in estimates:
            continue
        pricing = get_model(r.provider, r.model)
        if pricing:
            estimates[key] = {
                "input": typical_input_tokens(pricing),
                "output": typical_output_tokens(pricing),
            }

    # Fetch actual usage
    usage_data = fetch_all_usage(provider=provider, days=days)
    if not usage_data:
        return {
            "error": "No usage data returned. Check API keys (ANTHROPIC_ADMIN_API_KEY, OPENAI_API_KEY, OPENROUTER_API_KEY)."
        }

    # Compute calibration
    models: dict[str, ModelCalibration] = {}
    for key, actual in usage_data.items():
        est = estimates.get(key)
        if not est:
            continue
        est_input = est["input"]
        est_output = est["output"]
        if est_input == 0 or est_output == 0:
            continue

        input_ratio = max(0.001, min(100, actual["avg_input"] / est_input))
        output_ratio = max(0.001, min(100, actual["avg_output"] / est_output))

        models[key] = ModelCalibration(
            input_ratio=input_ratio,
            output_ratio=output_ratio,
            sample_size=actual["request_count"],
            confidence=compute_confidence(actual["request_count"]),
            actual_avg_input=actual["avg_input"],
            actual_avg_output=actual["avg_output"],
            estimated_avg_input=est_input,
            estimated_avg_output=est_output,
        )

    if not models:
        return {"error": "No matching models found between codebase and usage data."}

    cal_data = CalibrationData(
        version=1,
        calibrated_at=datetime.now(UTC).isoformat(),
        models=models,
    )

    if not dry_run:
        save_calibration(cal_data, scan_path)

    return cal_data.model_dump()
