from __future__ import annotations

import json
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QImage, QPainter
from PyQt6.QtWidgets import QApplication, QMessageBox

from case_research import (
    CHECKLIST_ITEMS,
    build_case_research_instruction,
    build_case_research_query,
    build_episode_script,
    tracker_claims,
    tracker_lead_urls,
)
from case_tracker import CaseRecord, SHEET_URL
from case_tracker_ui import CaseTrackerPanel
from episode_blueprint import write_episode_blueprint
from ui import ProductionStudio


TITLE_CARD_SECONDS = 8.0


def project_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
    return slug or "case-episode"


def build_script_template(case: CaseRecord) -> str:
    """Backward-compatible name for the curated research-first episode script."""
    return build_episode_script(case)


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
        self.tracker_panel.research_requested.connect(self.research_and_compile_case)
        self.tracker_panel.script_template_requested.connect(self.fill_script_template)
        self.tracker_panel.timeline_card_requested.connect(self.add_case_card_to_timeline)
        self.tracker_panel.blueprint_requested.connect(self.edit_episode_blueprint)
        self.main_layout.insertWidget(0, self.tracker_panel)

    def start_case_project(self, case: CaseRecord, show_message: bool = True):
        if self.fetch_tasks:
            QMessageBox.information(self, "Production active", "Finish the current job before starting another case.")
            return False
        if self.project is not None:
            self.save_case_details()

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
        (self.project.root / "episode_brief.md").write_text(
            f"# Episode research brief: {case.name}\n\n"
            f"- Case ID: {case.case_id}\n- Category: {case.category}\n"
            f"- Jurisdiction: {case.jurisdiction}\n- Primary footage type: {case.footage_type}\n"
            f"- Tracker production status: {case.production_status}\n\n"
            f"## Footage / court-cam lead (UNVERIFIED)\n{case.footage_leads or 'No lead supplied.'}\n\n"
            f"## Paper-trail / FOIA lead (UNVERIFIED)\n{case.records_leads or 'No lead supplied.'}\n\n"
            f"## Plot twist / contradiction claim (UNVERIFIED)\n{case.plot_twist or 'No claim supplied.'}\n\n"
            "## Verification checklist\n"
            + "".join(f"- [ ] {label}\n" for _, label in CHECKLIST_ITEMS)
            + f"\nSource tracker: {SHEET_URL}\n",
            encoding="utf-8",
        )

        # Import directly into the project shell: curated intro, body outline, and outro.
        template = build_episode_script(case)
        self.project.script = template
        self.script_box.setPlainText(template)
        self.case_name_input.setText(case.name)
        self.episode_name_input.setText(f"{case.case_id} - {case.name}")
        self.case_status_input.setText("Research pending primary-source verification")
        self.outcome_input.setText("Pending primary-source verification")
        self.research_notes_input.setPlainText(
            "All tracker entries are unverified research leads. Confirm the full case timeline, "
            "verdict, sentence, appeal disposition, responses, and source provenance against "
            "primary records. Footage reuse rights are not established."
        )
        self.target_minutes_input.setValue(30)
        self.save_case_details()
        state = {
            "case_id": case.case_id,
            "checklist": {item_id: False for item_id, _ in CHECKLIST_ITEMS},
            "claims": {
                claim["claim_id"]: {"verified": False, "source": ""}
                for claim in tracker_claims(case)
            },
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        (self.project.root / "research_status.json").write_text(
            json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        write_episode_blueprint(case, self.project.root / "episode_blueprint.md")
        self.project.save()
        self.tracker_panel.set_project(self.project.root, case)
        self.refresh_assets()
        self.refresh_timeline()
        self.log(f"Imported {case.case_id} into {self.project.root}; curated intro/outro added to the script editor; all tracker claims start unverified.")
        if show_message:
            QMessageBox.information(
                self,
                "Case imported into project shell",
                f"Created {self.project.root}\n\nThe project includes case metadata, a research brief, curated intro/outro script draft, and an editable fact-check checklist. Tracker claims are UNVERIFIED until you add evidence citations and mark them verified.",
            )

    def research_and_compile_case(self, case: CaseRecord):
        if self.start_case_project(case, show_message=False) is False:
            return
        if self.project is None:
            return

        self.archive_query_input.setText(build_case_research_query(case))
        self.ai_instruction_input.setText(build_case_research_instruction(case))
        self.project.case_info["research_prompt"] = self.ai_instruction_input.text()
        existing_urls = {source.get("url") for source in self.project.sources}
        for url, label in tracker_lead_urls(case):
            if url in existing_urls:
                continue
            try:
                self.project.add_source(
                    title=f"Tracker lead: {label}",
                    url=url,
                    publisher="Case tracker",
                    source_type="tracker lead",
                    notes=(
                        "Unverified link supplied by the case tracker. The page may be fetched for "
                        "research text only; no footage or other media is downloaded, and reuse "
                        "rights remain unverified."
                    ),
                )
                existing_urls.add(url)
            except ValueError as exc:
                self.log(f"Skipped invalid tracker source URL {url}: {exc}")
        self.project.case_info["research_compile_only"] = True
        self.project.case_info["research_compilation_status"] = "running"
        self.project.save()
        self.tabs.setCurrentIndex(1)
        self.workflow_stack.setCurrentIndex(3)
        self.research_and_build_episode()

    def edit_episode_blueprint(self, case: CaseRecord):
        if self.project is None or self.tracker_panel.project_case_id != case.case_id:
            QMessageBox.warning(self, "No active case project", "Import this case into a project shell before editing its blueprint.")
            return

        from PyQt6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QPushButton, QTextEdit, QVBoxLayout

        blueprint_path = self.project.root / "episode_blueprint.md"
        editor_dialog = QDialog(self)
        editor_dialog.setWindowTitle(f"Episode Blueprint — {case.name}")
        editor_dialog.resize(900, 700)
        layout = QVBoxLayout(editor_dialog)
        editor = QTextEdit()
        try:
            if not blueprint_path.exists():
                write_episode_blueprint(case, blueprint_path)
            editor.setPlainText(blueprint_path.read_text(encoding="utf-8"))
        except OSError as exc:
            QMessageBox.warning(self, "Could not open blueprint", str(exc))
            return
        layout.addWidget(editor)

        buttons = QHBoxLayout()
        save_button = QPushButton("Save to project")
        export_button = QPushButton("Export copy…")
        close_button = QPushButton("Close")
        buttons.addWidget(save_button)
        buttons.addWidget(export_button)
        buttons.addStretch(1)
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

        def save_project_blueprint():
            try:
                blueprint_path.write_text(editor.toPlainText(), encoding="utf-8")
                self.log(f"Saved editable episode blueprint: {blueprint_path}")
            except OSError as exc:
                QMessageBox.warning(editor_dialog, "Could not save blueprint", str(exc))

        def export_blueprint():
            export_path, _ = QFileDialog.getSaveFileName(
                editor_dialog,
                "Export episode blueprint",
                f"{self.project.name}-episode-blueprint.md",
                "Markdown files (*.md);;All files (*)",
            )
            if not export_path:
                return
            try:
                Path(export_path).write_text(editor.toPlainText(), encoding="utf-8")
            except OSError as exc:
                QMessageBox.warning(editor_dialog, "Could not export blueprint", str(exc))

        save_button.clicked.connect(save_project_blueprint)
        export_button.clicked.connect(export_blueprint)
        close_button.clicked.connect(editor_dialog.accept)
        editor_dialog.exec()

    def fill_script_template(self, case: CaseRecord):
        if self.script_box.toPlainText().strip():
            answer = QMessageBox.question(
                self,
                "Replace current script?",
                "The script editor already contains text. Replace it with the selected case template?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        template = build_episode_script(case)
        self.script_box.setPlainText(template)
        if self.project is not None and self.tracker_panel.project_case_id == case.case_id:
            self.project.script = template
            self.project.save()
        self.log(f"Loaded curated research-first intro/outro for {case.case_id}; verify tracker leads before using as fact.")

    def add_case_card_to_timeline(self, case: CaseRecord):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Import a case into a project shell first.")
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
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", help="Open an existing project folder")
    args = parser.parse_args()
    app = QApplication([])
    window = CaseTrackerStudio()
    if args.project:
        window.open_project_path(args.project)
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
