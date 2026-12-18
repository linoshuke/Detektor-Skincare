"""Make the repository root importable for tests and scripts.

`pytest` (without ``python -m``) puts the test directory on ``sys.path`` but not
the repository root, so ``import scripts.eval_agent`` fails. Adding the root here
keeps both ``uv run pytest`` and ``uv run python -m pytest`` working.
"""

from __future__ import annotations

import sys
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("ENVIRONMENT", "test")
