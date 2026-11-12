"""Small tracker panel for selecting a case to start a production project."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QTextEdit, QVBoxLayout, QWidget

from case_tracker import CaseRecord, fetch_cases


class CaseTrackerPanel(QWidget):
    start_requested = pyqtSignal(object)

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

        self.start_button = QPushButton("Start production project for selected case")
        self.start_button.setEnabled(False)
        self.start_button.clicked.connect(self.start_selected_case)
        layout.addWidget(self.start_button)
        self.cases: list[CaseRecord] = []

    def refresh_cases(self):
        self.refresh_button.setEnabled(False)
        self.refresh_button.setText("Loading…")
        try:
            self.cases = fetch_cases()
            self.case_picker.clear()
            for case in self.cases:
                self.case_picker.addItem(f"{case.case_id} — {case.name}")
            self.start_button.setEnabled(bool(self.cases))
            self.details.setPlainText(f"Loaded {len(self.cases)} cases from the public tracker. Select a case to review its production leads.")
            self.show_selected_case(self.case_picker.currentIndex())
        except Exception as exc:
            self.cases = []
            self.case_picker.clear()
            self.start_button.setEnabled(False)
            self.details.setPlainText(f"Could not load the tracker: {exc}\n\nCheck your internet connection and confirm the Google Sheet is shared for viewing.")
        finally:
            self.refresh_button.setEnabled(True)
            self.refresh_button.setText("Refresh tracker")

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
            f"{content}\n\nSource: Google Sheets case tracker. Treat descriptions as research leads, not verified findings; check original records before publishing."
        )

    def start_selected_case(self):
        index = self.case_picker.currentIndex()
        if 0 <= index < len(self.cases):
            self.start_requested.emit(self.cases[index])
