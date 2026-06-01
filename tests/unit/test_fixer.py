"""Tests for tokenlens.fixer module."""

from tokenlens.fixer import apply_model_swap


class TestApplyModelSwap:
    def test_double_quotes(self):
        content = 'model = "gpt-4o"\nother = "stuff"\n'
        result = apply_model_swap(content, 1, "gpt-4o", "gpt-4o-mini")
        assert result is not None
        assert '"gpt-4o-mini"' in result["content"]
        assert '"gpt-4o"' not in result["content"]

    def test_single_quotes(self):
        content = "model = 'gpt-4o'\n"
        result = apply_model_swap(content, 1, "gpt-4o", "gpt-4o-mini")
        assert result is not None
        assert "'gpt-4o-mini'" in result["content"]

    def test_backtick_quotes(self):
        content = "const model = `gpt-4o`;\n"
        result = apply_model_swap(content, 1, "gpt-4o", "gpt-4o-mini")
        assert result is not None
        assert "`gpt-4o-mini`" in result["content"]

    def test_preserves_surrounding_content(self):
        content = 'line1\nmodel: "gpt-4o",\nline3\n'
        result = apply_model_swap(content, 2, "gpt-4o", "gpt-4o-mini")
        assert result is not None
        lines = result["content"].split("\n")
        assert lines[0] == "line1"
        assert lines[2] == "line3"

    def test_returns_none_when_not_found(self):
        content = 'model = "claude-sonnet-4-20250514"\n'
        result = apply_model_swap(content, 1, "gpt-4o", "gpt-4o-mini")
        assert result is None

    def test_search_window_finds_nearby_lines(self):
        lines = [""] * 5 + ['model: "gpt-4o"'] + [""] * 5
        content = "\n".join(lines)
        result = apply_model_swap(content, 5, "gpt-4o", "gpt-4o-mini")
        assert result is not None

    def test_returns_actual_line_number(self):
        content = 'first\nsecond\nmodel = "gpt-4o"\nfourth\n'
        result = apply_model_swap(content, 3, "gpt-4o", "gpt-4o-mini")
        assert result is not None
        assert result["actual_line"] == 3

    def test_only_replaces_first_occurrence_on_line(self):
        content = 'x = "gpt-4o" + "gpt-4o"\n'
        result = apply_model_swap(content, 1, "gpt-4o", "gpt-4o-mini")
        assert result is not None
        # Only first occurrence replaced
        assert result["content"].count("gpt-4o-mini") == 1
        assert result["content"].count("gpt-4o") == 2  # "gpt-4o-mini" + remaining "gpt-4o"
