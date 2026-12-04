"""Resolve the detector choices exposed by the gate API and CLI."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal


DetectorProfile = Literal["default", "multi-session"]
CANDIDATE_DIR = Path(__file__).resolve().parents[1] / "ml/experimental_validation/normal-sessions-2026-12-03"


class DetectorUnavailable(RuntimeError):
    """The frozen candidate cannot be used."""


def detector_files(profile: DetectorProfile) -> tuple[Path | None, Path | None]:
    if profile == "default":
        return None, None

    model = CANDIDATE_DIR / "candidate.joblib"
    data = CANDIDATE_DIR / "calibration.csv"
    try:
        expected = json.loads((CANDIDATE_DIR / "frozen-models.json").read_text(encoding="utf-8"))[profile]
        actual = hashlib.sha256(model.read_bytes()).hexdigest()
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise DetectorUnavailable("The multi-session detector files are unavailable.") from exc
    if actual != expected or not data.is_file():
        raise DetectorUnavailable("The multi-session detector no longer matches its saved evidence.")
    return model, data
