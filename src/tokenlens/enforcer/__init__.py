"""Enforcement — pre-commit hooks, CI gate generation, budget policy."""

from __future__ import annotations

import os
import stat
from pathlib import Path

PRE_COMMIT_HOOK = """#!/bin/sh
# TokenLens cost check — blocks commits that exceed budget thresholds
# Installed by: tokenlens init
# Config: tokenlens.config.json

tokenlens check .
"""

PRE_PUSH_HOOK = """#!/bin/sh
# TokenLens cost diff — compares HEAD against main before push
# Installed by: tokenlens init
# Config: tokenlens.config.json (budgets.block threshold)

tokenlens diff --format table 2>&1
"""

GITHUB_ACTION_WORKFLOW = """name: TokenLens Cost Check
on:
  pull_request:
    branches: [main]

jobs:
  cost-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install tokenlens
      - run: tokenlens diff --base origin/main --head HEAD --format markdown
"""

CONFIG_TEMPLATE = {
    "defaultVolume": 1000,
    "ignore": ["node_modules", "dist", "build", "test", "__tests__", "*.test.ts", "*.spec.ts"],
    "budgets": {"warn": 2000, "block": 50000},
}


def find_git_root(start_dir: str) -> str | None:
    """Walk up from start_dir to find .git directory."""
    current = Path(start_dir).resolve()
    while True:
        if (current / ".git").exists():
            return str(current)
        parent = current.parent
        if parent == current:
            return None
        current = parent


def detect_hook_manager(git_root: str) -> str:
    """Detect hook manager: husky, lefthook, or git."""
    root = Path(git_root)
    if (root / ".husky").exists():
        return "husky"
    if (root / "lefthook.yml").exists() or (root / ".lefthook.yml").exists():
        return "lefthook"
    return "git"


def install_hook(hooks_dir: str, hook_name: str, content: str) -> str:
    """Install a git hook. Returns 'created', 'exists', or 'updated'."""
    hook_path = Path(hooks_dir) / hook_name

    if hook_path.exists():
        existing = hook_path.read_text()
        if "tokenlens" in existing.lower():
            return "exists"
        hook_path.write_text(existing + "\n" + content)
        hook_path.chmod(hook_path.stat().st_mode | stat.S_IEXEC)
        return "updated"

    hook_path.parent.mkdir(parents=True, exist_ok=True)
    hook_path.write_text(content)
    hook_path.chmod(hook_path.stat().st_mode | stat.S_IEXEC)
    return "created"


def setup_hooks(git_root: str, hook_type: str = "pre-commit") -> str:
    """Install git hooks. Returns status message."""
    manager = detect_hook_manager(git_root)
    content = PRE_PUSH_HOOK if hook_type == "pre-push" else PRE_COMMIT_HOOK

    if manager == "husky":
        hooks_dir = os.path.join(git_root, ".husky")
    elif manager == "lefthook":
        return "lefthook detected — add tokenlens check to your lefthook.yml manually"
    else:
        hooks_dir = os.path.join(git_root, ".git", "hooks")

    result = install_hook(hooks_dir, hook_type, content)
    return f"{result} {hook_type} hook ({manager})"


def create_config(project_dir: str) -> str | None:
    """Create tokenlens.config.json if it doesn't exist. Returns path or None."""
    import json

    config_path = Path(project_dir) / "tokenlens.config.json"
    if config_path.exists():
        return None
    config_path.write_text(json.dumps(CONFIG_TEMPLATE, indent=2) + "\n")
    return str(config_path)


def generate_ci_workflow(project_dir: str) -> str:
    """Generate GitHub Actions workflow file."""
    workflow_dir = Path(project_dir) / ".github" / "workflows"
    workflow_dir.mkdir(parents=True, exist_ok=True)
    workflow_path = workflow_dir / "tokenlens-cost-check.yml"
    workflow_path.write_text(GITHUB_ACTION_WORKFLOW)
    return str(workflow_path)
