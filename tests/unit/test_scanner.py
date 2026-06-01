"""Tests for tokenlens.scanner module."""

from pathlib import Path

import pytest

from tokenlens.models import Provider
from tokenlens.scanner import scan_directory


@pytest.fixture
def project_dir(tmp_path: Path) -> Path:
    """Create a temp project with various API call patterns."""
    src = tmp_path / "src"
    src.mkdir()
    # Python file with Anthropic SDK call
    (src / "chat.py").write_text(
        "from anthropic import Anthropic\n"
        "client = Anthropic()\n"
        "response = client.messages.create(\n"
        '    model="claude-sonnet-4-20250514",\n'
        "    max_tokens=1024,\n"
        ")\n"
    )
    # JS file with OpenAI SDK call and extractable prompts
    (src / "openai.js").write_text(
        "const openai = new OpenAI();\n"
        "const resp = await openai.chat.completions.create({\n"
        '  model: "gpt-4o",\n'
        '  system: "You are a helpful assistant",\n'
        '  messages: [{role: "user", content: "Hi there"}],\n'
        "});\n"
    )
    # File that should be ignored (test file pattern)
    (src / "app.test.ts").write_text(
        'const resp = await openai.chat.completions.create({\n  model: "gpt-4o",\n});\n'
    )
    # Non-supported extension
    (tmp_path / "readme.md").write_text("# Hello\n")
    return tmp_path


def test_scan_finds_anthropic_call(project_dir: Path):
    results = scan_directory(str(project_dir))
    anthropic_results = [r for r in results if r.provider == Provider.ANTHROPIC]
    assert len(anthropic_results) == 1
    assert anthropic_results[0].model == "claude-sonnet-4-20250514"
    assert anthropic_results[0].framework == "anthropic-sdk"


def test_scan_finds_openai_call(project_dir: Path):
    results = scan_directory(str(project_dir))
    openai_results = [r for r in results if r.provider == Provider.OPENAI]
    assert len(openai_results) == 1
    assert openai_results[0].model == "gpt-4o"


def test_scan_ignores_test_files(project_dir: Path):
    results = scan_directory(str(project_dir))
    test_file_results = [r for r in results if "test" in r.file_path]
    assert len(test_file_results) == 0


def test_scan_ignores_unsupported_extensions(project_dir: Path):
    results = scan_directory(str(project_dir))
    md_results = [r for r in results if r.file_path.endswith(".md")]
    assert len(md_results) == 0


def test_scan_extracts_system_prompt(project_dir: Path):
    results = scan_directory(str(project_dir))
    openai_results = [r for r in results if r.provider == Provider.OPENAI]
    assert openai_results[0].system_prompt == "You are a helpful assistant"


def test_scan_extracts_max_tokens(project_dir: Path):
    results = scan_directory(str(project_dir))
    anthropic_results = [r for r in results if r.provider == Provider.ANTHROPIC]
    assert anthropic_results[0].max_output_tokens == 1024


def test_scan_empty_directory(tmp_path: Path):
    results = scan_directory(str(tmp_path))
    assert results == []


def test_scan_comment_lines_ignored(tmp_path: Path):
    (tmp_path / "commented.py").write_text(
        '# client.messages.create(\n#   model="claude-sonnet-4-20250514"\n# )\n'
    )
    results = scan_directory(str(tmp_path))
    assert results == []


def test_scan_custom_ignore_patterns(project_dir: Path):
    results = scan_directory(str(project_dir), ignore=["**/chat.py"])
    anthropic_results = [r for r in results if r.provider == Provider.ANTHROPIC]
    assert len(anthropic_results) == 0
