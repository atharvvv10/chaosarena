"""Generate and validate a structured incident report."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from controller.storage import replace_text

from .incident import Incident
from .llm import LLMClient, TemplateLLM, default_client
from .prompt import build_prompt
from .sections import REQUIRED_SECTIONS


class ReporterError(RuntimeError):
    """Raised when a report is missing required sections."""


@dataclass
class IncidentReport:
    incident: Incident
    text: str
    backend: str

    def as_dict(self) -> dict:
        return {
            "backend": self.backend,
            "version": self.incident.version,
            "verdict": self.incident.verdict,
            "score": self.incident.score,
            "text": self.text,
        }


import re

def _heading_present(text: str, section: str) -> bool:
    target = section.lower()
    for raw_line in text.splitlines():
        line = raw_line.strip().lower()
        if not line:
            continue
        if line == target:
            return True
        if line.startswith("## ") and line[3:].strip() == target:
            return True
        if line.startswith("**") and line.endswith("**") and line.strip("*").strip() == target:
            return True
        if re.match(r"^\d+\.\s*" + re.escape(target) + r"$", line):
            return True
    return False


def missing_sections(text: str) -> list[str]:
    """Accept common heading styles from templates and real LLM responses."""
    return [section for section in REQUIRED_SECTIONS if not _heading_present(text, section)]


class IncidentReporter:
    """Turn facts into a validated Markdown report using the chosen backend."""

    def __init__(self, client: LLMClient | None = None) -> None:
        self.client = client or default_client()

    def report(self, incident: Incident) -> IncidentReport:
        text = self.client.complete(build_prompt(incident), incident.as_dict()).strip()
        missing = missing_sections(text)
        if missing:
            raise ReporterError(
                "report is missing required sections: " + ", ".join(missing)
            )
        return IncidentReport(
            incident=incident,
            text=text,
            backend=getattr(self.client, "name", type(self.client).__name__),
        )


DEFAULT_REPORT_FILE = Path("ml/incident_report.md")


def render_report(payload: dict) -> IncidentReport:
    """Derive the offline report directly from the selected battle bundle."""
    return IncidentReporter(TemplateLLM()).report(Incident.from_bundle(payload))


def write_report(payload: dict, path: Path | str = DEFAULT_REPORT_FILE) -> IncidentReport:
    """Regenerate the offline report for one recorded battle bundle."""
    report = render_report(payload)
    replace_text(Path(path), report.text)
    return report
