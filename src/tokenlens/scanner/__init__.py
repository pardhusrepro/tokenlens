"""Code scanner — detects LLM API calls in source files via regex pattern matching."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import NamedTuple

from tokenlens.models import Provider, ScanResult

SUPPORTED_EXTENSIONS = {"ts", "tsx", "js", "jsx", "mjs", "cjs", "py"}

IGNORE_PATTERNS = [
    "**/node_modules/**",
    "**/dist/**",
    "**/build/**",
    "**/out/**",
    "**/.git/**",
    "**/*.test.ts",
    "**/*.test.js",
    "**/*.test.tsx",
    "**/*.spec.ts",
    "**/*.spec.js",
    "**/__tests__/**",
    "**/*.d.ts",
]


class PatternDef(NamedTuple):
    """A regex pattern for detecting LLM API calls."""

    regex: re.Pattern[str]
    provider: Provider | None  # None = infer from model ID
    framework: str


PATTERNS: list[PatternDef] = [
    PatternDef(re.compile(r"\.messages\.create\s*\("), Provider.ANTHROPIC, "anthropic-sdk"),
    PatternDef(re.compile(r"\.messages\.stream\s*\("), Provider.ANTHROPIC, "anthropic-sdk"),
    PatternDef(re.compile(r"\.chat\.completions\.create\s*\("), Provider.OPENAI, "openai-sdk"),
    PatternDef(re.compile(r"\.chat\.completions\.stream\s*\("), Provider.OPENAI, "openai-sdk"),
    PatternDef(re.compile(r"\.generateContent\s*\("), Provider.GOOGLE, "google-genai"),
    PatternDef(re.compile(r"\.generate_content\s*\("), Provider.GOOGLE, "google-genai"),
    PatternDef(re.compile(r"\.responses\.create\s*\("), Provider.OPENAI, "openai-sdk"),
    PatternDef(re.compile(r"\bgenerateText\s*\("), None, "vercel-ai-sdk"),
    PatternDef(re.compile(r"\bstreamText\s*\("), None, "vercel-ai-sdk"),
    PatternDef(re.compile(r"\bgenerateObject\s*\("), None, "vercel-ai-sdk"),
    PatternDef(re.compile(r"\bstreamObject\s*\("), None, "vercel-ai-sdk"),
    PatternDef(re.compile(r"new\s+ChatAnthropic\s*\("), Provider.ANTHROPIC, "langchain"),
    PatternDef(re.compile(r"new\s+ChatOpenAI\s*\("), Provider.OPENAI, "langchain"),
    PatternDef(re.compile(r"new\s+ChatGoogleGenerativeAI\s*\("), Provider.GOOGLE, "langchain"),
    PatternDef(re.compile(r"new\s+ChatXAI\s*\("), Provider.XAI, "langchain"),
    PatternDef(re.compile(r"new\s+ChatBedrock(?:Converse)?\s*\("), None, "langchain"),
    PatternDef(re.compile(r"new\s+AzureChatOpenAI\s*\("), Provider.OPENAI, "langchain"),
    PatternDef(re.compile(r"\binvoke_model(?:_with_response_stream)?\s*\("), None, "bedrock-sdk"),
    PatternDef(re.compile(r"\.converse(?:_stream)?\s*\("), None, "bedrock-sdk"),
    PatternDef(re.compile(r"new\s+AzureOpenAI\s*\("), Provider.OPENAI, "azure-openai-sdk"),
    PatternDef(re.compile(r"\blitellm\.(?:a?completion|a?text_completion)\s*\("), None, "litellm"),
]


def _is_comment_line(line: str, ext: str) -> bool:
    """Check if a line is a comment."""
    trimmed = line.lstrip()
    if trimmed.startswith("//") or trimmed.startswith("#"):
        return True
    if trimmed.startswith("/*") or trimmed.startswith("*") or trimmed.startswith("*/"):
        return True
    return bool(ext == "py" and (trimmed.startswith('"""') or trimmed.startswith("'''")))


def _infer_provider_from_model(model_id: str) -> Provider | None:
    """Infer provider from model ID string."""
    from tokenlens.providers import normalize_model_id

    raw = model_id.lower()

    # Platform prefix detection
    if raw.startswith("bedrock/anthropic.") or raw.startswith("anthropic."):
        return Provider.ANTHROPIC
    if raw.startswith("azure/") or raw.startswith("azure_ai/"):
        return Provider.OPENAI
    if raw.startswith("vertex_ai/"):
        return Provider.GOOGLE

    # Gateway routing prefixes
    if re.match(r"^(aws|gcp|azure)/anthropic/", raw):
        return Provider.ANTHROPIC
    if re.match(r"^(aws|gcp|azure)/openai/", raw):
        return Provider.OPENAI
    if re.match(r"^(aws|gcp|azure)/google/", raw):
        return Provider.GOOGLE
    if raw.startswith("anthropic/"):
        return Provider.ANTHROPIC

    # Normalize and match by model name
    normalized = normalize_model_id(model_id).lower()
    if normalized.startswith("claude"):
        return Provider.ANTHROPIC
    if normalized.startswith(("gpt-", "o1", "o3", "o4")):
        return Provider.OPENAI
    if normalized.startswith("gemini"):
        return Provider.GOOGLE
    if normalized.startswith("grok"):
        return Provider.XAI
    if normalized.startswith("sonar"):
        return Provider.PERPLEXITY
    return None


def _extract_model_id(window: list[str]) -> str | None:
    """Extract model ID from a context window of lines."""
    joined = "\n".join(window)

    # Standard: model: "model-id" or model="model-id"
    m = re.search(r'model\s*[:=]\s*["\']([^"\'\n]+)["\']', joined)
    if m:
        return m.group(1)

    # Template literal
    m = re.search(r"model\s*[:=]\s*`([^`\n]+)`", joined)
    if m:
        if "${" in m.group(1):
            return None
        return m.group(1)

    # Bedrock SDK
    m = re.search(r'modelId\s*[:=]\s*["\']([^"\'\n]+)["\']', joined)
    if m:
        return m.group(1)

    # Vercel AI SDK provider factory
    m = re.search(r'model\s*:\s*\w+\(\s*["\']([^"\'\n]+)["\']', joined)
    if m:
        return m.group(1)

    return None


def _extract_max_output_tokens(window: list[str]) -> int | None:
    """Extract max_tokens setting from context window."""
    joined = "\n".join(window)
    m = re.search(
        r"(?:max_tokens|maxTokens|max_output_tokens|maxOutputTokens)\s*[:=]\s*(\d+)", joined
    )
    if m:
        val = int(m.group(1))
        return val if val > 0 else None
    return None


def _extract_prompts(window: list[str]) -> tuple[str | None, str | None]:
    """Extract system and user prompts from context window."""

    def _find(lines: list[str], pattern: re.Pattern[str]) -> str | None:
        for line in lines:
            m = pattern.search(line)
            if m and m.group(1):
                return m.group(1)
        return None

    system_prompt = _find(window, re.compile(r'system\s*:\s*["\']([^"\']{1,500})["\']')) or _find(
        window,
        re.compile(r'role\s*:\s*["\']system["\']\s*,\s*content\s*:\s*["\']([^"\']{1,500})["\']'),
    )

    user_prompt = (
        _find(window, re.compile(r'content\s*:\s*["\']([^"\']{1,500})["\']'))
        or _find(window, re.compile(r'\buser\s*:\s*["\']([^"\']{1,500})["\']'))
        or _find(window, re.compile(r'prompt\s*[:=]\s*["\']([^"\']{1,500})["\']'))
    )

    return system_prompt, user_prompt


def _find_next_call_site(lines: list[str], start_line: int, skip: int = 1) -> int:
    """Find the next API call site line after start_line."""
    for j in range(start_line + skip, len(lines)):
        line = lines[j]
        if any(p.regex.search(line) for p in PATTERNS):
            return j
    return len(lines)


def _get_context_window(
    lines: list[str], line_index: int, after: int = 20, multiline_match: bool = False
) -> list[str]:
    """Get bounded context window around a line."""
    start = max(0, line_index - 3)
    raw_end = min(len(lines) - 1, line_index + after)
    next_call = _find_next_call_site(lines, line_index, 2 if multiline_match else 1)
    end = min(raw_end, next_call - 1)
    return lines[start : end + 1]


def _scan_file(file_path: str, relative_base: str) -> list[ScanResult]:
    """Scan a single file for LLM API calls."""
    try:
        with open(file_path, encoding="utf-8", errors="ignore") as f:
            content = f.read()
    except (OSError, PermissionError):
        return []

    lines = content.split("\n")
    results: list[ScanResult] = []
    relative_path = os.path.relpath(file_path, relative_base)
    ext = Path(file_path).suffix.lstrip(".")
    matched_lines: set[int] = set()

    for i, line in enumerate(lines):
        if i in matched_lines:
            continue
        if _is_comment_line(line, ext):
            continue

        # Join current + next line for multiline chain detection
        joined2 = line.rstrip() + (lines[i + 1].lstrip() if i + 1 < len(lines) else "")

        matched_direct = any(p.regex.search(line) for p in PATTERNS)
        matched_joined = (
            not matched_direct and line.strip() and any(p.regex.search(joined2) for p in PATTERNS)
        )

        if not matched_direct and not matched_joined:
            continue

        if matched_joined:
            matched_lines.add(i + 1)

        for pattern in PATTERNS:
            if not pattern.regex.search(line) and not pattern.regex.search(joined2):
                continue

            window = _get_context_window(lines, i, 20, matched_joined)
            model_id = _extract_model_id(window)

            # Infer provider from model if pattern provider is None
            inferred = _infer_provider_from_model(model_id) if model_id else None
            provider = inferred or pattern.provider
            if not provider:
                continue

            system_prompt, user_prompt = _extract_prompts(window)
            max_output_tokens = _extract_max_output_tokens(window)
            is_dynamic = not model_id or (not system_prompt and not user_prompt)

            results.append(
                ScanResult(
                    file_path=relative_path,
                    line_number=i + 1,
                    provider=provider,
                    model=model_id,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    max_output_tokens=max_output_tokens,
                    is_dynamic=is_dynamic,
                    framework=pattern.framework,
                )
            )
            break  # Only first pattern per line

    return results


def _matches_glob(path: str, pattern: str) -> bool:
    """Simple glob matching for ignore patterns."""
    import fnmatch

    # Normalize separators
    path = path.replace("\\", "/")
    pattern = pattern.replace("\\", "/")
    return fnmatch.fnmatch(path, pattern)


def _should_ignore(file_path: str, ignore_patterns: list[str]) -> bool:
    """Check if a file should be ignored."""
    return any(_matches_glob(file_path, pattern) for pattern in ignore_patterns)


def scan_directory(dir_path: str, ignore: list[str] | None = None) -> list[ScanResult]:
    """Scan a directory for LLM API calls."""
    absolute_dir = os.path.abspath(dir_path)
    all_ignore = IGNORE_PATTERNS + (ignore or [])
    all_results: list[ScanResult] = []

    for root, _dirs, filenames in os.walk(absolute_dir):
        for filename in filenames:
            ext = Path(filename).suffix.lstrip(".")
            if ext not in SUPPORTED_EXTENSIONS:
                continue

            full_path = os.path.join(root, filename)
            rel_path = os.path.relpath(full_path, absolute_dir)

            if _should_ignore(rel_path, all_ignore):
                continue

            results = _scan_file(full_path, absolute_dir)
            all_results.extend(results)

    all_results.sort(key=lambda r: (r.file_path, r.line_number))
    return all_results
