from pathlib import Path

import pytest


@pytest.fixture
def sample_source_dir(tmp_path: Path) -> Path:
    """Temp directory with sample source files for scanning tests."""
    (tmp_path / "example.py").write_text("def hello():\n    return 'world'\n")
    (tmp_path / "module.js").write_text("function add(a, b) { return a + b; }\n")
    return tmp_path
