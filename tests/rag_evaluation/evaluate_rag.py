"""Command-line entry point for the on-demand RAG evaluation."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.rag_evaluation.processing.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
