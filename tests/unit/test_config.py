"""Tests for tokenlens.config module."""

import json
from pathlib import Path

import pytest

from tokenlens.config import getEnvVolume, load_config, resolveVolume
from tokenlens.models import OverrideConfig, TokenLensConfig


@pytest.fixture
def config_file(tmp_path: Path) -> Path:
    config = {
        "defaultVolume": 500,
        "ignore": ["**/vendor/**"],
        "overrides": [
            {"pattern": "src/hot-path/**", "volume": 5000},
        ],
        "budgets": {
            "warn": 100,
            "block": 500,
        },
    }
    path = tmp_path / "tokenlens.config.json"
    path.write_text(json.dumps(config))
    return path


def test_load_config_from_path(config_file: Path):
    cfg = load_config(str(config_file))
    assert cfg is not None
    assert cfg.default_volume == 500
    assert cfg.ignore == ["**/vendor/**"]
    assert len(cfg.overrides) == 1
    assert cfg.overrides[0].pattern == "src/hot-path/**"
    assert cfg.overrides[0].volume == 5000


def test_load_config_budgets(config_file: Path):
    cfg = load_config(str(config_file))
    assert cfg is not None
    assert cfg.budgets is not None
    assert cfg.budgets.warn == 100
    assert cfg.budgets.block == 500


def test_load_config_returns_none_for_missing():
    cfg = load_config("/nonexistent/path/tokenlens.config.json")
    assert cfg is None


def test_load_config_from_env(tmp_path: Path, monkeypatch):
    config = {"defaultVolume": 2000}
    path = tmp_path / "tokenlens.config.json"
    path.write_text(json.dumps(config))
    monkeypatch.setenv("TOKENLENS_CONFIG", str(path))
    cfg = load_config()
    assert cfg is not None
    assert cfg.default_volume == 2000


def test_load_config_deprecated_api_fields(tmp_path: Path):
    config = {"apiUrl": "https://example.com", "apiKey": "secret"}
    path = tmp_path / "tokenlens.config.json"
    path.write_text(json.dumps(config))
    cfg = load_config(str(path))
    assert cfg is not None
    assert cfg.telemetry is not None
    assert cfg.telemetry.backend == "inferwise-cloud"
    assert cfg.telemetry.endpoint == "https://example.com"


class TestResolveVolume:
    def test_cli_explicit_takes_priority(self):
        config = TokenLensConfig(default_volume=500)
        vol = resolveVolume(config, "any/file.py", cli_volume=2000, cli_volume_explicit=True)
        assert vol == 2000

    def test_override_match(self):
        config = TokenLensConfig(
            default_volume=500,
            overrides=[OverrideConfig(pattern="src/hot/*", volume=9000)],
        )
        vol = resolveVolume(config, "src/hot/app.py", cli_volume=None, cli_volume_explicit=False)
        assert vol == 9000

    def test_config_default(self):
        config = TokenLensConfig(default_volume=750)
        vol = resolveVolume(config, "other/file.py", cli_volume=None, cli_volume_explicit=False)
        assert vol == 750

    def test_fallback_1000(self):
        vol = resolveVolume(None, "file.py", cli_volume=None, cli_volume_explicit=False)
        assert vol == 1000

    def test_env_volume(self, monkeypatch):
        monkeypatch.setenv("TOKENLENS_VOLUME", "3000")
        vol = resolveVolume(None, "file.py", cli_volume=None, cli_volume_explicit=False)
        assert vol == 3000

    def test_env_volume_named(self, monkeypatch):
        monkeypatch.setenv("TOKENLENS_VOLUME", "high")
        vol = resolveVolume(None, "file.py", cli_volume=None, cli_volume_explicit=False)
        assert vol == 10000


class TestGetEnvVolume:
    def test_returns_none_when_unset(self, monkeypatch):
        monkeypatch.delenv("TOKENLENS_VOLUME", raising=False)
        assert getEnvVolume() is None

    def test_parses_integer(self, monkeypatch):
        monkeypatch.setenv("TOKENLENS_VOLUME", "5000")
        assert getEnvVolume() == 5000

    def test_parses_named(self, monkeypatch):
        monkeypatch.setenv("TOKENLENS_VOLUME", "low")
        assert getEnvVolume() == 100
