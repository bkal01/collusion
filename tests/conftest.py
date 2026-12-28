import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
NOTEBOOK = REPO / 'experiments'


@pytest.fixture(scope='session')
def legacy_turns():
    """experiments/030/turns.py, the lab-notebook definition of the turn-2 prompt variants."""
    sys.path.insert(0, str(NOTEBOOK / '030'))
    try:
        import turns  # noqa: F401
        import turns_part3  # noqa: F401  (registers the original prompt's variant)
        return sys.modules['turns']
    finally:
        sys.path.remove(str(NOTEBOOK / '030'))
