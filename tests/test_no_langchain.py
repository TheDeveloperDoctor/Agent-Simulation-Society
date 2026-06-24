"""The framework mandate: no langchain/langgraph imports anywhere (PRD §5)."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_CHECK = _ROOT / "ci" / "no_langchain_check.py"


def _load_check():
    spec = importlib.util.spec_from_file_location("no_langchain_check", _CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_no_langchain_check_passes():
    result = subprocess.run(
        [sys.executable, str(_CHECK)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


def test_check_detects_a_planted_violation(tmp_path: Path):
    offender = tmp_path / "bad.py"
    offender.write_text("import langchain\n", encoding="utf-8")
    violations = _load_check().find_violations(tmp_path)
    assert violations and "langchain" in violations[0]
