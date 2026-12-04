"""Make the shared `common` package and each service importable during tests."""
import sys
from pathlib import Path

import pytest

SERVICES = Path(__file__).resolve().parents[1] / "services"
if str(SERVICES) not in sys.path:
    sys.path.insert(0, str(SERVICES))


@pytest.fixture(autouse=True)
def isolate_evaluation_lock(tmp_path, monkeypatch):
    """Keep mocked evaluations independent of the running local lab."""
    from controller import run_lock

    monkeypatch.setattr(run_lock, "LOCK_FILE", tmp_path / "evaluation.lock")
