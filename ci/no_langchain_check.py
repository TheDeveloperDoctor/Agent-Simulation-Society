#!/usr/bin/env python3
"""Fail the build if any LangChain import sneaks into the codebase (PRD §5, §15).

weaveflow is the mandated framework. Bridges use ``weaveflow.from_callable`` only;
``langchain``, ``langgraph`` and ``langchain_*`` imports are forbidden everywhere.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# Match `import langchain...`, `from langchain... import`, langgraph and langchain_* variants.
FORBIDDEN = re.compile(r"^\s*(?:import|from)\s+(langchain\w*|langgraph)\b", re.MULTILINE)
SCAN_ROOTS = ("src", "tests", "configs")
THIS_FILE = Path(__file__).resolve()


def find_violations(root: Path) -> list[str]:
    """Return ``path:line`` strings for every forbidden import found under *root*."""
    violations: list[str] = []
    for path in root.rglob("*.py"):
        if path.resolve() == THIS_FILE:
            continue
        text = path.read_text(encoding="utf-8")
        for match in FORBIDDEN.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            violations.append(f"{path}:{line}: forbidden import '{match.group(1)}'")
    return violations


def main() -> int:
    base = Path(__file__).resolve().parent.parent
    violations: list[str] = []
    for name in SCAN_ROOTS:
        root = base / name
        if root.exists():
            violations.extend(find_violations(root))

    if violations:
        print("LangChain imports are forbidden (PRD §5). Found:", file=sys.stderr)
        for v in violations:
            print(f"  {v}", file=sys.stderr)
        return 1

    print("no-langchain check passed: no langchain/langgraph imports found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
