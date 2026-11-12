"""Small tracker panel for selecting a case to start a production project."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QTextEdit, QVBoxLayout, QWidget

from case_tracker import CaseRecord, fetch_cases


class CaseTrackerPanel(QWidget):
    start_requested = pyqtSignal(object)
    script_template_requested = pyqtSignal(object)
    timeline_card_requested = pyqtSignal(object)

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
        self.details.setMaximumHeight(150)
        self.details.setPlaceholderText("Choose Refresh tracker to load the public case tracker.")
        layout.addWidget(self.details)

        action_row = QHBoxLayout()
        self.start_button = QPushButton("Start production project")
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
        layout.addLayout(action_row)
        self.cases: list[CaseRecord] = []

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
            self.script_button.setEnabled(available)
            self.timeline_button.setEnabled(available)
            self.details.setPlainText(f"Loaded {len(self.cases)} cases from the public tracker. Select a case to preview its production leads.")
            self.show_selected_case(self.case_picker.currentIndex())
        except Exception as exc:
            self.cases = []
            self.case_picker.clear()
            self.start_button.setEnabled(False)
            self.script_button.setEnabled(False)
            self.timeline_button.setEnabled(False)
            self.details.setPlainText(f"Could not load the tracker: {exc}\n\nCheck your internet connection and confirm the Google Sheet is shared for viewing.")
        finally:
            self.refresh_button.setEnabled(True)
            self.refresh_button.setText("Refresh tracker")

    def selected_case(self) -> CaseRecord | None:
        index = self.case_picker.currentIndex()
        return self.cases[index] if 0 <= index < len(self.cases) else None

    def show_selected_case(self, index: int):
        if not 0 <= index < len(self.cases):
            return
        case = self.cases[index]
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
            f"{case.case_id} — {case.name}\n\n{content}\n\nSource: Google Sheets case tracker. Treat descriptions as research leads, not verified findings; check original records before publishing."
        )

    def start_selected_case(self):
        case = self.selected_case()
        if case is not None:
            self.start_requested.emit(case)

    def create_script_template(self):
        case = self.selected_case()
        if case is not None:
            self.script_template_requested.emit(case)

    def add_case_card(self):
        case = self.selected_case()
        if case is not None:
            self.timeline_card_requested.emit(case)
