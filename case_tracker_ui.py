"""Case tracker, fact-check checklist, and claim-verification controls."""

from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from case_research import CHECKLIST_ITEMS, tracker_claims
from case_tracker import CaseRecord, fetch_cases


CLAIM_COLUMN_MAX_WIDTH = 340


class CaseTrackerPanel(QWidget):
    start_requested = pyqtSignal(object)
    research_requested = pyqtSignal(object)
    script_template_requested = pyqtSignal(object)
    timeline_card_requested = pyqtSignal(object)
    blueprint_requested = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        title_row = QHBoxLayout()
        title_row.addWidget(QLabel("Episode cases from Google Sheets"))
        self.refresh_button = QPushButton("Refresh tracker")
        self.refresh_button.clicked.connect(self.refresh_cases)
        title_row.addWidget(self.refresh_button)
        layout.addLayout(title_row)

        self.case_picker = QComboBox()
        self.case_picker.currentIndexChanged.connect(self.show_selected_case)
        layout.addWidget(self.case_picker)

        self.details = QTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(120)
        self.details.setPlaceholderText("Choose Refresh tracker to load the public case tracker.")
        layout.addWidget(self.details)

        action_row = QHBoxLayout()
        self.start_button = QPushButton("Import case into project shell")
        self.start_button.setEnabled(False)
        self.start_button.clicked.connect(self.start_selected_case)
        action_row.addWidget(self.start_button)

        self.script_button = QPushButton("Use case script template")
        self.script_button.setEnabled(False)
        self.script_button.clicked.connect(self.create_script_template)
        action_row.addWidget(self.script_button)

        self.timeline_button = QPushButton("Add case card to timeline")
        self.timeline_button.setEnabled(False)
        self.timeline_button.clicked.connect(self.add_case_card)
        action_row.addWidget(self.timeline_button)
        self.blueprint_button = QPushButton("Edit/export episode blueprint")
        self.blueprint_button.setEnabled(False)
        self.blueprint_button.clicked.connect(self.edit_episode_blueprint)
        action_row.addWidget(self.blueprint_button)
        layout.addLayout(action_row)

        self.research_button = QPushButton("Research & compile draft blueprint")
        self.research_button.setEnabled(False)
        self.research_button.setToolTip(
            "Search public sources, create an unverified scene outline and export a blueprint. "
            "Does not download footage, render, or publish."
        )
        self.research_button.clicked.connect(self.research_selected_case)
        layout.addWidget(self.research_button)

        layout.addWidget(QLabel("Fact-check checklist (saved to the active case project)"))
        self.checklist = QTreeWidget()
        self.checklist.setHeaderHidden(True)
        self.checklist.setMaximumHeight(145)
        for item_id, label in CHECKLIST_ITEMS:
            item = QTreeWidgetItem([label])
            item.setData(0, Qt.ItemDataRole.UserRole, item_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Unchecked)
            self.checklist.addTopLevelItem(item)
        self.checklist.itemChanged.connect(self._on_checklist_changed)
        layout.addWidget(self.checklist)

        claim_header = QHBoxLayout()
        claim_header.addWidget(QLabel("Tracker claims / leads — all start UNVERIFIED"))
        self.verify_button = QPushButton("Mark selected verified")
        self.verify_button.clicked.connect(self.verify_selected_claim)
        claim_header.addWidget(self.verify_button)
        self.unverify_button = QPushButton("Mark unverified")
        self.unverify_button.clicked.connect(self.unverify_selected_claim)
        claim_header.addWidget(self.unverify_button)
        layout.addLayout(claim_header)

        self.claim_table = QTableWidget(0, 3)
        self.claim_table.setHorizontalHeaderLabels(["Tracker field / claim", "Status", "Evidence source / citation (editable)"])
        claim_header = self.claim_table.horizontalHeader()
        claim_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        claim_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        claim_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        claim_header.setMaximumSectionSize(CLAIM_COLUMN_MAX_WIDTH)
        self.claim_table.setColumnWidth(0, 300)
        self.claim_table.setWordWrap(True)
        self.claim_table.setMaximumHeight(185)
        self.claim_table.itemChanged.connect(self._on_claim_item_changed)
        self.claim_table.itemSelectionChanged.connect(self._update_verification_controls)
        layout.addWidget(self.claim_table)
        self.cases: list[CaseRecord] = []
        self.project_root: Path | None = None
        self.project_case_id: str | None = None
        self._loading_research = False

    def refresh_cases(self):
        self.refresh_button.setEnabled(False)
        self.refresh_button.setText("Loading…")
        try:
            self.cases = fetch_cases()
            self.case_picker.clear()
            for case in self.cases:
                self.case_picker.addItem(f"{case.case_id} — {case.name}")
            available = bool(self.cases)
            self.start_button.setEnabled(available)
            self.research_button.setEnabled(available)
            self.script_button.setEnabled(available)
            self.timeline_button.setEnabled(available)
            self.show_selected_case(self.case_picker.currentIndex())
        except Exception as exc:
            self.cases = []
            self.case_picker.clear()
            self.start_button.setEnabled(False)
            self.research_button.setEnabled(False)
            self.script_button.setEnabled(False)
            self.timeline_button.setEnabled(False)
            self.blueprint_button.setEnabled(False)
            self.details.setPlainText(f"Could not load the tracker: {exc}\n\nCheck your internet connection and confirm the Google Sheet is shared for viewing.")
            self.claim_table.setRowCount(0)
        finally:
            self.refresh_button.setEnabled(True)
            self.refresh_button.setText("Refresh tracker")
            self._update_verification_controls()

    def selected_case(self) -> CaseRecord | None:
        index = self.case_picker.currentIndex()
        return self.cases[index] if 0 <= index < len(self.cases) else None

    def set_project(self, root: str | Path | None, case: CaseRecord | None):
        self.project_root = Path(root) if root is not None else None
        self.project_case_id = case.case_id if self.project_root is not None and case is not None else None
        selected = self.selected_case()
        self.blueprint_button.setEnabled(selected is not None and self.project_root is not None and self.project_case_id == selected.case_id)
        if selected is not None:
            self._render_research_controls(selected)

    def show_selected_case(self, index: int):
        if not 0 <= index < len(self.cases):
            self.blueprint_button.setEnabled(False)
            self.claim_table.setRowCount(0)
            self._update_verification_controls()
            return
        case = self.cases[index]
        self.blueprint_button.setEnabled(self.project_root is not None and self.project_case_id == case.case_id)
        fields = (
            ("Category", case.category),
            ("Jurisdiction", case.jurisdiction),
            ("Footage type", case.footage_type),
            ("Footage / court-cam leads", case.footage_leads),
            ("Records / FOIA leads", case.records_leads),
            ("Narration setup", case.narration_setup),
            ("Production status (sheet)", case.production_status),
            ("Plot twist / contradiction (sheet claim)", case.plot_twist),
        )
        content = "\n\n".join(f"{label}: {value}" for label, value in fields if value)
        self.details.setPlainText(
            f"{case.case_id} — {case.name}\n\n{content}\n\nSource: Google Sheets case tracker. Every field is an unverified lead until checked against primary evidence."
        )
        self._render_research_controls(case)

    def _read_state(self, case: CaseRecord) -> dict:
        if self.project_root is None or self.project_case_id != case.case_id:
            return {}
        path = self.project_root / "research_status.json"
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
            return state if state.get("case_id") == case.case_id else {}
        except (OSError, ValueError):
            return {}

    def _render_research_controls(self, case: CaseRecord):
        state = self._read_state(case)
        checklist_state = state.get("checklist", {})
        claims_state = state.get("claims", {})
        enabled = self.project_root is not None and self.project_case_id == case.case_id
        stale_review_found = False

        self._loading_research = True
        try:
            for index in range(self.checklist.topLevelItemCount()):
                item = self.checklist.topLevelItem(index)
                item_id = item.data(0, Qt.ItemDataRole.UserRole)
                item.setCheckState(0, Qt.CheckState.Checked if checklist_state.get(item_id, False) else Qt.CheckState.Unchecked)
                item.setDisabled(not enabled)

            claims = tracker_claims(case)
            self.claim_table.setRowCount(len(claims))
            for row, claim in enumerate(claims):
                saved = claims_state.get(claim["claim_id"], {})
                stale_review = (
                    bool(saved.get("verified", False))
                    and saved.get("claim_text") != claim["text"]
                )
                stale_review_found = stale_review_found or stale_review
                verified = (
                    bool(saved.get("verified", False))
                    and bool(saved.get("source", "").strip())
                    and not stale_review
                )
                label = QTableWidgetItem(f"{claim['field']}: {claim['text']}")
                label.setData(Qt.ItemDataRole.UserRole, claim["claim_id"])
                label.setData(Qt.ItemDataRole.UserRole + 1, claim["text"])
                label.setFlags(label.flags() & ~Qt.ItemFlag.ItemIsEditable)
                status = QTableWidgetItem("VERIFIED" if verified else "UNVERIFIED")
                status.setFlags(status.flags() & ~Qt.ItemFlag.ItemIsEditable)
                status.setForeground(Qt.GlobalColor.darkGreen if verified else Qt.GlobalColor.darkRed)
                source = QTableWidgetItem(saved.get("source", ""))
                source.setToolTip("Add a primary-source citation, URL, docket/page, or footage timestamp before marking verified.")
                self.claim_table.setItem(row, 0, label)
                self.claim_table.setItem(row, 1, status)
                self.claim_table.setItem(row, 2, source)
            self.claim_table.setEnabled(enabled)
            self.claim_table.resizeRowsToContents()
        finally:
            self._loading_research = False
        if stale_review_found and enabled:
            try:
                self._save_state(case)
            except OSError as exc:
                QMessageBox.warning(self, "Could not save claim review reset", str(exc))
        self._update_verification_controls()

    def _current_claim_key(self) -> str | None:
        row = self.claim_table.currentRow()
        label = self.claim_table.item(row, 0) if row >= 0 else None
        return label.data(Qt.ItemDataRole.UserRole) if label else None

    def _update_verification_controls(self):
        active = self.project_root is not None and self.project_case_id == getattr(self.selected_case(), "case_id", None)
        row = self.claim_table.currentRow()
        has_claim = row >= 0 and self.claim_table.item(row, 0) is not None
        source = self.claim_table.item(row, 2).text().strip() if has_claim and self.claim_table.item(row, 2) else ""
        is_verified = has_claim and self.claim_table.item(row, 1).text() == "VERIFIED"
        self.verify_button.setEnabled(active and has_claim and bool(source) and not is_verified)
        self.unverify_button.setEnabled(active and has_claim and is_verified)
        self.verify_button.setToolTip("A source citation is required before a tracker claim can be marked verified.")

    def _save_state(self, case: CaseRecord):
        if self.project_root is None or self.project_case_id != case.case_id:
            return
        path = self.project_root / "research_status.json"
        existing = self._read_state(case)
        checklist = {}
        for index in range(self.checklist.topLevelItemCount()):
            item = self.checklist.topLevelItem(index)
            checklist[item.data(0, Qt.ItemDataRole.UserRole)] = item.checkState(0) == Qt.CheckState.Checked
        claims = {}
        for row in range(self.claim_table.rowCount()):
            label = self.claim_table.item(row, 0)
            status = self.claim_table.item(row, 1)
            source = self.claim_table.item(row, 2)
            if label and status:
                claims[label.data(Qt.ItemDataRole.UserRole)] = {
                    "verified": status.text() == "VERIFIED",
                    "source": source.text().strip() if source else "",
                    "claim_text": label.data(Qt.ItemDataRole.UserRole + 1) or "",
                }
        payload = {
            "case_id": case.case_id,
            "checklist": checklist,
            "claims": claims,
            "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def _on_checklist_changed(self, _item, _column):
        if self._loading_research:
            return
        case = self.selected_case()
        if case is not None:
            try:
                self._save_state(case)
            except OSError as exc:
                QMessageBox.warning(self, "Could not save checklist", str(exc))

    def _on_claim_item_changed(self, item):
        if self._loading_research or item.column() != 2:
            return
        status = self.claim_table.item(item.row(), 1)
        if status is not None:
            status.setText("UNVERIFIED")
            status.setForeground(Qt.GlobalColor.darkRed)
        case = self.selected_case()
        if case is not None:
            try:
                self._save_state(case)
            except OSError as exc:
                QMessageBox.warning(self, "Could not save source citation", str(exc))
        self._update_verification_controls()

    def verify_selected_claim(self):
        row = self.claim_table.currentRow()
        if row < 0 or not self.claim_table.item(row, 2).text().strip():
            QMessageBox.warning(self, "Source required", "Add a source citation or reference in the third column before marking this claim verified.")
            return
        self.claim_table.item(row, 1).setText("VERIFIED")
        self.claim_table.item(row, 1).setForeground(Qt.GlobalColor.darkGreen)
        case = self.selected_case()
        if case is not None:
            self._save_state(case)
        self._update_verification_controls()

    def unverify_selected_claim(self):
        row = self.claim_table.currentRow()
        if row < 0:
            return
        self.claim_table.item(row, 1).setText("UNVERIFIED")
        self.claim_table.item(row, 1).setForeground(Qt.GlobalColor.darkRed)
        case = self.selected_case()
        if case is not None:
            self._save_state(case)
        self._update_verification_controls()

    def start_selected_case(self):
        case = self.selected_case()
        if case is not None:
            self.start_requested.emit(case)

    def research_selected_case(self):
        case = self.selected_case()
        if case is not None:
            self.research_requested.emit(case)

    def create_script_template(self):
        case = self.selected_case()
        if case is not None:
            self.script_template_requested.emit(case)

    def add_case_card(self):
        case = self.selected_case()
        if case is not None:
            self.timeline_card_requested.emit(case)

    def edit_episode_blueprint(self):
        case = self.selected_case()
        if case is not None and self.project_root is not None and self.project_case_id == case.case_id:
            self.blueprint_requested.emit(case)
