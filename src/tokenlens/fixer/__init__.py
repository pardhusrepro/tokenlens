"""Fixer module — applies model swap recommendations to source files."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from tokenlens.models import AppliedSwap, ApplyResult, ModelSwap, SkippedSwap

SEARCH_WINDOW = 10


def apply_model_swap(
    file_content: str,
    line_number: int,
    current_model: str,
    suggested_model: str,
) -> dict[str, object] | None:
    """Replace current_model with suggested_model near line_number, preserving quote style."""
    lines = file_content.splitlines()
    start = max(0, line_number - SEARCH_WINDOW)
    end = min(len(lines), line_number + SEARCH_WINDOW)

    for i in range(start, end):
        line = lines[i]
        for quote in ('"', "'", "`"):
            token = f"{quote}{current_model}{quote}"
            if token in line:
                lines[i] = line.replace(token, f"{quote}{suggested_model}{quote}", 1)
                return {"content": "\n".join(lines), "actual_line": i + 1}
    return None


def apply_recommendations(
    swaps: list[ModelSwap],
    base_path: str,
    dry_run: bool = False,
) -> ApplyResult:
    """Apply swaps grouped by file, bottom-to-top to preserve line numbers."""
    applied: list[AppliedSwap] = []
    skipped: list[SkippedSwap] = []
    total_savings = 0.0

    by_file: dict[str, list[ModelSwap]] = defaultdict(list)
    for s in swaps:
        by_file[s.file].append(s)

    for file_rel, file_swaps in by_file.items():
        path = Path(base_path) / file_rel
        if not path.exists():
            for s in file_swaps:
                skipped.append(
                    SkippedSwap(
                        file=s.file,
                        line=s.line,
                        from_model=s.current_model,
                        to_model=s.suggested_model,
                        reason="file not found",
                    )
                )
            continue

        content = path.read_text()
        modified = False
        sorted_swaps = sorted(file_swaps, key=lambda s: s.line, reverse=True)

        for s in sorted_swaps:
            result = apply_model_swap(content, s.line, s.current_model, s.suggested_model)
            if result is None:
                skipped.append(
                    SkippedSwap(
                        file=s.file,
                        line=s.line,
                        from_model=s.current_model,
                        to_model=s.suggested_model,
                        reason="model string not found as literal",
                    )
                )
            else:
                content = result["content"]  # type: ignore[assignment]
                modified = True
                applied.append(
                    AppliedSwap(
                        file=s.file,
                        line=s.line,
                        from_model=s.current_model,
                        to_model=s.suggested_model,
                    )
                )
                total_savings += s.monthly_savings

        if modified and not dry_run:
            path.write_text(content)

    return ApplyResult(
        applied=applied,
        skipped=skipped,
        total_applied=len(applied),
        total_skipped=len(skipped),
        estimated_monthly_savings=total_savings,
    )
