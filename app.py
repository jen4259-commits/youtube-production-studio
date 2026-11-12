from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from PyQt6.QtWidgets import QApplication, QMessageBox

from case_tracker import CaseRecord, SHEET_URL
from case_tracker_ui import CaseTrackerPanel
from ui import ProductionStudio


def project_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
    return slug or "case-episode"


class CaseTrackerStudio(ProductionStudio):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YouTube Production Studio — Case Tracker")
        self.tracker_panel = CaseTrackerPanel(self)
        self.tracker_panel.start_requested.connect(self.start_case_project)
        self.main_layout.insertWidget(0, self.tracker_panel)

    def start_case_project(self, case: CaseRecord):
        base_slug = project_slug(f"{case.case_id}-{case.name}")
        projects_dir = Path("projects")
        projects_dir.mkdir(parents=True, exist_ok=True)
        project_name = base_slug
        suffix = 2
        while (projects_dir / project_name).exists():
            project_name = f"{base_slug}-{suffix}"
            suffix += 1

        self.project_name_input.setText(project_name)
        self.create_project()
        if self.project is None:
            return

        record = {
            **case.to_dict(),
            "source_sheet": SHEET_URL,
            "imported_at": datetime.now(timezone.utc).isoformat(),
            "verification_note": "Tracker content is a research lead; verify claims against primary records before publication.",
        }
        (self.project.root / "case_tracker.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        brief = [
            f"# Episode research brief: {case.name}",
            "",
            f"- Case ID: {case.case_id}",
            f"- Category: {case.category}",
            f"- Jurisdiction: {case.jurisdiction}",
            f"- Primary footage type: {case.footage_type}",
            f"- Tracker production status: {case.production_status}",
            "",
            "## Footage and court-cam leads",
            case.footage_leads or "No lead supplied.",
            "",
            "## Paper-trail / FOIA leads",
            case.records_leads or "No lead supplied.",
            "",
            "## Narration setup supplied by tracker",
            case.narration_setup or "No setup supplied.",
            "",
            "## Plot twist / contradiction claimed by tracker — verify before use",
            case.plot_twist or "No claim supplied.",
            "",
            "## Verification checklist",
            "- Locate and review the original court filings, records, and full source footage.",
            "- Confirm dates, names, quotations, legal outcomes, and context against primary sources.",
            "- Distinguish allegations, testimony, findings, and established facts in the final script.",
            "- The tracker labels are leads, not evidence that materials are linked, available, or cleared for reuse.",
            "",
            f"Source tracker: {SHEET_URL}",
        ]
        (self.project.root / "episode_brief.md").write_text("\n".join(brief) + "\n", encoding="utf-8")
        self.project.save()
        self.log(f"Started case project: {self.project.root} (tracker metadata and research brief saved)")
        QMessageBox.information(
            self,
            "Case project ready",
            f"Created {self.project.root}\n\nThe tracker metadata and verification-first episode brief are saved in the project folder. Add reviewed footage and an original script before rendering.",
        )


def main():
    app = QApplication([])
    window = CaseTrackerStudio()
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
