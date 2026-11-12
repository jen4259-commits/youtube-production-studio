from __future__ import annotations

import json
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QImage, QPainter
from PyQt6.QtWidgets import QApplication, QMessageBox

from case_tracker import CaseRecord, SHEET_URL
from case_tracker_ui import CaseTrackerPanel
from ui import ProductionStudio


TITLE_CARD_SECONDS = 8.0


def project_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
    return slug or "case-episode"


def build_script_template(case: CaseRecord) -> str:
    """Create a research-first script outline without presenting tracker claims as fact."""
    return "\n".join([
        f"EPISODE: {case.name}",
        f"CASE ID: {case.case_id}",
        f"JURISDICTION: {case.jurisdiction or '[confirm jurisdiction]'}",
        "",
        "EDITORIAL NOTE: This is an outline based on tracker leads. Verify every claim against primary records and source footage before narration or publication.",
        "",
        "COLD OPEN (30–45 seconds)",
        "[Use a verified moment or record. Cite the source and timestamp. Do not state the tracker’s plot summary as established fact.]",
        "",
        "1. WHAT IS DOCUMENTED",
        f"Category / context: {case.category or '[research and verify]'}",
        "[Establish the timeline from court records, official documents, and on-record sources. Separate allegations from findings.]",
        "",
        "2. THE RECORD AND THE FOOTAGE",
        f"Footage lead from tracker: {case.footage_leads or '[locate original footage]'}",
        f"Records lead from tracker: {case.records_leads or '[locate primary records]'}",
        "[Confirm provenance, dates, completeness, context, and reuse rights. Add source citations and timestamps.]",
        "",
        "3. THE QUESTION / POSSIBLE CONTRADICTION",
        f"Tracker claim to investigate (not verified): {case.plot_twist or '[identify question from verified sources]'}",
        "[Present competing accounts fairly. Explain what the evidence does and does not establish.]",
        "",
        "4. NARRATION AND SCENE PLAN",
        f"Tracker setup suggestion (optional): {case.narration_setup or '[develop after research]'}",
        "[Write narration only after the fact-check and source log are complete.]",
        "",
        "5. OUTCOME AND WHAT REMAINS UNKNOWN",
        "[Use verified court outcomes or agency records; note unresolved questions and relevant responses.]",
        "",
        "SOURCE / FACT-CHECK LOG",
        "- Primary record and page / docket reference: [add source]",
        "- Footage source and timestamp: [add source]",
        "- Subject / agency response: [request and record response, if appropriate]",
        "- Reuse permission / license status: [confirm]",
    ])


def create_case_title_card(project, case: CaseRecord) -> str:
    """Create an explicit research-placeholder card and add it as an 8-second timeline visual."""
    image = QImage(1920, 1080, QImage.Format.Format_RGB32)
    image.fill(QColor("#101827"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QColor("#66d9ef"))
    painter.setFont(QFont("Arial", 30, QFont.Weight.Bold))
    painter.drawText(100, 160, 1720, 60, Qt.AlignmentFlag.AlignLeft, "CASE TRACKER • RESEARCH LEAD")
    painter.setPen(QColor("#ffffff"))
    painter.setFont(QFont("Arial", 54, QFont.Weight.Bold))
    painter.drawText(100, 280, 1720, 250, Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap, case.name)
    painter.setPen(QColor("#cbd5e1"))
    painter.setFont(QFont("Arial", 32))
    context = " • ".join(part for part in (case.case_id, case.jurisdiction, case.category) if part)
    painter.drawText(100, 600, 1720, 150, Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap, context)
    painter.setPen(QColor("#fbbf24"))
    painter.setFont(QFont("Arial", 28, QFont.Weight.Bold))
    painter.drawText(100, 900, 1720, 70, Qt.AlignmentFlag.AlignLeft, "PLACEHOLDER — VERIFY CLAIMS AND CLEAR FOOTAGE BEFORE PUBLICATION")
    painter.end()

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as temp_file:
        temp_path = Path(temp_file.name)
    try:
        if not image.save(str(temp_path), "PNG"):
            raise OSError("Could not save the case title-card image.")
        asset = project.add_asset("image", str(temp_path))
    finally:
        temp_path.unlink(missing_ok=True)

    project.add_timeline_item(asset["id"], project.total_duration(), TITLE_CARD_SECONDS, role="video")
    project.save()
    return asset["path"]


class CaseTrackerStudio(ProductionStudio):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YouTube Production Studio — Case Tracker")
        self.tracker_panel = CaseTrackerPanel(self)
        self.tracker_panel.start_requested.connect(self.start_case_project)
        self.tracker_panel.script_template_requested.connect(self.fill_script_template)
        self.tracker_panel.timeline_card_requested.connect(self.add_case_card_to_timeline)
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

    def fill_script_template(self, case: CaseRecord):
        if self.script_box.toPlainText().strip():
            answer = QMessageBox.question(
                self,
                "Replace current script?",
                "The script editor already contains text. Replace it with the selected case template?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        template = build_script_template(case)
        self.script_box.setPlainText(template)
        if self.project is not None:
            self.project.script = template
            self.project.save()
        self.log(f"Loaded research-first script template for {case.case_id}; verify tracker leads before using them as facts.")

    def add_case_card_to_timeline(self, case: CaseRecord):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Start a production project for this case first.")
            return
        try:
            path = create_case_title_card(self.project, case)
            self.refresh_assets()
            self.refresh_timeline()
            self.log(f"Added research-placeholder title card to timeline: {path}")
            QMessageBox.information(
                self,
                "Case card added",
                f"Added an 8-second research-placeholder card to the end of the timeline.\n\n{path}\n\nThe card is visibly marked for verification; it is not evidence or a substitute for cleared source footage.",
            )
        except Exception as exc:
            self.log(f"Could not add case card: {exc}")
            QMessageBox.critical(self, "Could not add case card", str(exc))


def main():
    app = QApplication([])
    window = CaseTrackerStudio()
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
