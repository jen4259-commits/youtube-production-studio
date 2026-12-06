from __future__ import annotations
import asyncio
import mimetypes
import math
import os
import time
from datetime import datetime
from pathlib import Path
from dataclasses import asdict
import json
import re
from types import SimpleNamespace
from urllib.parse import unquote, urlsplit

from PyQt6.QtCore import QObject, QRunnable, QThreadPool, QTimer, QUrl, Qt, pyqtSignal
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget
from moviepy.editor import AudioFileClip
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QDialog,
    QFormLayout,
    QHeaderView,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QProgressBar,
    QSizePolicy,
    QPushButton,
    QFileDialog,
    QScrollArea,
    QStackedWidget,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from blueprint import export_blueprint
from production_fulfillment import write_report, runtime_floor, apply_manifest, voice_parts
from research_handoff import preserve_result, load_result
from legacy_production_bridge import build as build_automatic_episode
from delivery_tools import write_receipt, verify_receipt
from editorial_radar import scan as scan_radar, queue_candidates, DEFAULT_KEYWORDS, release_plan
from research import OllamaClient
from zoneinfo import ZoneInfo
from credentials import CredentialStoreError, store_api_key
from drive_archive import archive_episode_to_drive
from narration import export_capcut_scripts, record_narration, split_tts_text
from jinxd_production import (
    ProductionMediaError,
    build_episode_plan,
    default_library_root,
)
from project_manager import (
    Project,
    normalize_dialogue_turns,
    parse_dialogue_text,
    scene_script_text,
)
from research import ResearchServiceError, create_ai_client
from source_research import (
    SourceResearchEngine,
    MAX_MEDIA_BYTES,
    research_and_draft_episode,
    summarize_findings,
)
from render import render_project
from subtitles import build_project_subtitles, build_subtitles, validate_srt


def _dialogue_for_draft(draft):
    dialogue = draft.get("dialogue")
    if dialogue:
        return normalize_dialogue_turns(dialogue)
    tagged_narration = str(draft.get("narration", "")).strip()
    if tagged_narration:
        return parse_dialogue_text(tagged_narration)
    raise ValueError(
        "AI scene has no speaker-tagged dialogue. Regenerate it with Karma, Anon, and Justice turns."
    )


APP_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #070b12;
    color: #f0f4fb;
    font-size: 13px;
}
QLabel {
    background: transparent;
}
QGroupBox {
    background-color: #101722;
    border: 1px solid #293547;
    border-radius: 17px;
    margin-top: 18px;
    padding: 18px 14px 14px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 8px;
    color: #c8d3e2;
}
QGroupBox#stepCaseCard { border-color: #35e7ff; }
QGroupBox#stepCaseCard::title { color: #35e7ff; }
QGroupBox#stepSourcesCard { border-color: #b98aff; }
QGroupBox#stepSourcesCard::title { color: #c9a7ff; }
QGroupBox#stepLedgerCard { border-color: #a1ff78; }
QGroupBox#stepLedgerCard::title { color: #b7ff99; }
QGroupBox#stepDraftCard { border-color: #ff6dc7; }
QGroupBox#stepDraftCard::title { color: #ff9add; }
QGroupBox#stepScenesCard { border-color: #ffd166; }
QGroupBox#stepScenesCard::title { color: #ffe09a; }
QGroupBox#stepExportCard { border-color: #35e7ff; }
QGroupBox#stepExportCard::title { color: #35e7ff; }
QLabel#workflowStepLabel {
    color: #35e7ff;
    font-size: 16px;
    font-weight: 800;
    padding: 4px 2px;
}
QLabel#workflowWhy {
    background-color: #101722;
    color: #dce5f0;
    border: 1px solid #344155;
    border-left: 4px solid #b98aff;
    border-radius: 14px;
    padding: 12px 15px;
}
QLabel#workflowRail {
    background-color: #101722;
    color: #6cf4ff;
    border: 1px solid #293547;
    border-radius: 15px;
    padding: 12px 16px;
    font-weight: 700;
}
QLabel#mediaDropArea, QLabel#sourceLinkDropArea {
    background-color: #0b111a;
    color: #75f2ff;
    border: 2px dashed #35e7ff;
    border-radius: 18px;
    padding: 15px;
    font-weight: 700;
}
QLabel#sourceLinkDropArea {
    color: #d0aaff;
    border-color: #b98aff;
}
QPushButton {
    background-color: #171f2b;
    color: #e9eff8;
    border: 1px solid #344155;
    border-radius: 16px;
    padding: 9px 14px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #222f3e;
    border-color: #667b95;
}
QPushButton:pressed {
    background-color: #111923;
}
QPushButton:disabled {
    color: #748093;
    background-color: #121923;
    border-color: #232d3a;
}
QPushButton#primaryButton {
    background-color: #35e7ff;
    color: #061017;
    border: 1px solid #35e7ff;
    font-weight: 800;
}
QPushButton#primaryButton:hover {
    background-color: #8af3ff;
    border-color: #8af3ff;
}
QPushButton#stepCaseButton {
    background-color: #35e7ff;
    color: #061017;
    border-color: #35e7ff;
}
QPushButton#stepSearchButton {
    background-color: #b98aff;
    color: #10091b;
    border-color: #b98aff;
}
QPushButton#stepAddButton {
    background-color: #a1ff78;
    color: #0a1605;
    border-color: #a1ff78;
}
QPushButton#stepVerifyButton {
    background-color: #ffd166;
    color: #1a1204;
    border-color: #ffd166;
}
QPushButton#stepDraftButton {
    background-color: #ff6dc7;
    color: #1c0715;
    border-color: #ff6dc7;
}
QPushButton#stepTimelineButton {
    background-color: #ffd166;
    color: #1a1204;
    border-color: #ffd166;
}
QPushButton#stepExportButton {
    background-color: #35e7ff;
    color: #061017;
    border-color: #35e7ff;
}
QPushButton#stepBackButton, QPushButton#stepNextButton {
    border-color: #35e7ff;
    color: #75f2ff;
    min-width: 120px;
}
QPushButton#stepNextButton {
    background-color: #35e7ff;
    color: #061017;
}
QPushButton#optionalButton {
    color: #a8b4c5;
    border-color: #4a5669;
}
QPushButton#sourceSearchButton {
    background-color: #171f2b;
    color: #c9a7ff;
    border-color: #795cb1;
}
QLineEdit, QComboBox, QCheckBox, QDoubleSpinBox, QTextEdit {
    background-color: #0b111a;
    color: #f0f4fb;
    border: 1px solid #344155;
    border-radius: 12px;
    padding: 8px 10px;
    selection-background-color: #38536b;
}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QTextEdit:focus {
    border: 1px solid #35e7ff;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QTabWidget::pane {
    background-color: #0c121b;
    border: 1px solid #293547;
    border-radius: 14px;
    top: -1px;
}
QTabBar::tab {
    background-color: #121a25;
    color: #a9b5c5;
    border: 1px solid #293547;
    border-bottom: none;
    border-top-left-radius: 12px;
    border-top-right-radius: 12px;
    padding: 10px 16px;
    margin-right: 5px;
}
QTabBar::tab:selected {
    background-color: #0c121b;
    color: #35e7ff;
    font-weight: 700;
}
QListWidget, QTableWidget {
    background-color: #0b111a;
    alternate-background-color: #111a25;
    color: #e9eff8;
    border: 1px solid #293547;
    border-radius: 12px;
    gridline-color: #253243;
    selection-background-color: #253d52;
    selection-color: #ffffff;
}
QHeaderView::section {
    background-color: #151f2c;
    color: #c5d0df;
    border: none;
    border-bottom: 1px solid #293547;
    padding: 9px;
    font-weight: 600;
}
QScrollArea {
    background: transparent;
    border: none;
}
QScrollBar:vertical {
    background: #101722;
    width: 12px;
    margin: 3px;
    border-radius: 6px;
}
QScrollBar::handle:vertical {
    background: #3a4b60;
    min-height: 30px;
    border-radius: 6px;
}
QScrollBar::handle:vertical:hover {
    background: #607995;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QToolTip {
    background-color: #172333;
    color: #ffffff;
    border: 1px solid #35e7ff;
    padding: 5px;
}
"""


class MediaDropArea(QLabel):
    files_dropped = pyqtSignal(list)

    def __init__(self):
        super().__init__(
            "DROP AUTHORIZED MEDIA HERE\n"
            "Video, audio, and image files · rights confirmation required"
        )
        self.setObjectName("mediaDropArea")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAcceptDrops(True)
        self.setMinimumHeight(78)

    def dragEnterEvent(self, event):
        if any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        paths = [
            url.toLocalFile()
            for url in event.mimeData().urls()
            if url.isLocalFile()
        ]
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()
        else:
            event.ignore()


class SourceLinkDropArea(QLabel):
    links_dropped = pyqtSignal(list)

    def __init__(self):
        super().__init__(
            "DROP PUBLIC SOURCE LINKS HERE\n"
            "Adds citations only · does not download pages or media"
        )
        self.setObjectName("sourceLinkDropArea")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAcceptDrops(True)
        self.setMinimumHeight(70)

    @staticmethod
    def extract_links(mime_data):
        candidates = [
            url.toString()
            for url in mime_data.urls()
            if url.scheme().lower() in {"http", "https"}
        ]
        if mime_data.hasText():
            candidates.extend(
                match.rstrip(".,);]")
                for match in re.findall(r"https?://[^\s<>]+", mime_data.text())
            )
        links = []
        seen = set()
        for candidate in candidates:
            parsed = urlsplit(candidate)
            if parsed.scheme in {"http", "https"} and parsed.netloc and candidate not in seen:
                links.append(candidate)
                seen.add(candidate)
        return links

    def dragEnterEvent(self, event):
        if self.extract_links(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        links = self.extract_links(event.mimeData())
        if links:
            self.links_dropped.emit(links)
            event.acceptProposedAction()
        else:
            event.ignore()


class _FetchSignals(QObject):
    completed = pyqtSignal(object)
    failed = pyqtSignal(str)
    progress = pyqtSignal(float)
    stage = pyqtSignal(str)


class _BackgroundTask(QRunnable):
    def __init__(self):
        super().__init__()
        self.setAutoDelete(False)
        self.signals = _FetchSignals()


class _FetchSourceTask(_BackgroundTask):
    def __init__(self, url: str, cache_path: str):
        super().__init__()
        self.url = url
        self.cache_path = cache_path

    def run(self):
        try:
            with SourceResearchEngine(cache_path=self.cache_path) as engine:
                source = engine.fetch(self.url)
            self.signals.completed.emit(source)
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class _RegistrySearchTask(_BackgroundTask):
    def __init__(self, provider: str, query: str, cache_path: str):
        super().__init__()
        self.provider = provider
        self.query = query
        self.cache_path = cache_path

    def run(self):
        try:
            with SourceResearchEngine(cache_path=self.cache_path) as engine:
                providers = None if self.provider == "all" else [self.provider]
                report = engine.search(self.query, providers=providers)
            self.signals.completed.emit((self.provider, report))
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class _CollectAndCheckTask(_BackgroundTask):
    def __init__(self, project_root: str, query: str, cache_path: str):
        super().__init__()
        self.project_root = project_root
        self.query = query
        self.cache_path = cache_path

    def run(self):
        try:
            with SourceResearchEngine(cache_path=self.cache_path) as engine:
                report = engine.search(self.query, rows_per_provider=5)
                checks = engine.check_links(source.url for source in report.sources)
            self.signals.completed.emit((self.project_root, report, checks))
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class _SummaryTask(_BackgroundTask):
    def __init__(
        self,
        urls: list[str],
        cache_path: str,
        question: str = "",
        provider: str = "openai",
    ):
        super().__init__()
        self.urls = urls
        self.cache_path = cache_path
        self.question = question
        self.provider = provider

    def run(self):
        try:
            with SourceResearchEngine(cache_path=self.cache_path) as engine:
                results = asyncio.run(engine.fetch_many(self.urls))
            sources = [result for result in results if not isinstance(result, dict)]
            failures = [result for result in results if isinstance(result, dict)]
            if not sources:
                raise ValueError("No selected source could be fetched.")
            summary = summarize_findings(
                sources,
                create_ai_client(self.provider),
                self.question,
            )
            self.signals.completed.emit((summary, failures, sources))
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class _AutoBuildTask(_BackgroundTask):
    def __init__(self, project_root):
        super().__init__()
        self.project_root = project_root

    def run(self):
        try:
            report = build_automatic_episode(self.project_root, self.signals.stage.emit)
            self.signals.completed.emit((self.project_root, report))
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class _FulfillmentTask(_BackgroundTask):
    def __init__(self, project_root, manifest_path):
        super().__init__()
        self.project_root = project_root
        self.manifest_path = Path(manifest_path)

    def run(self):
        try:
            project = Project.load(self.project_root)
            report = apply_manifest(project, json.loads(self.manifest_path.read_text(encoding="utf-8")), self.manifest_path.parent)
            self.signals.completed.emit((self.project_root, report))
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class _RadarTask(_BackgroundTask):
    def __init__(self, keywords, preferred):
        super().__init__()
        self.keywords = keywords
        self.preferred = preferred

    def run(self):
        try:
            root = Path("radar").resolve()
            root.mkdir(exist_ok=True)
            with SourceResearchEngine(cache_path=str(root / "radar_cache.sqlite3")) as engine:
                candidates, errors = asyncio.run(scan_radar(engine, OllamaClient(), self.keywords, self.preferred))
            candidates = queue_candidates(candidates, Path("projects").resolve())
            now = datetime.now(ZoneInfo("America/Chicago"))
            plan = release_plan(now, candidates)
            plan["provider_errors"] = errors
            plan["tracker_duplicate_check"] = "local candidate identity only; live tracker not checked"
            path = root / f"slate_{now:%Y%m%d_%H%M%S}.json"
            path.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
            self.signals.completed.emit((candidates, str(path)))
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class _EpisodeResearchTask(_BackgroundTask):
    def __init__(
        self,
        project_root: str,
        query: str,
        instruction: str,
        project_context: dict,
        cache_path: str,
        provider: str,
    ):
        super().__init__()
        self.project_root = project_root
        self.query = query
        self.instruction = instruction
        self.project_context = project_context
        self.cache_path = cache_path
        self.provider = provider

    def run(self):
        project = SimpleNamespace(**self.project_context)
        try:
            with SourceResearchEngine(cache_path=self.cache_path) as engine:
                result = asyncio.run(research_and_draft_episode(
                    engine,
                    create_ai_client(self.provider),
                    project,
                    self.instruction,
                    query=self.query,
                    strict_seed_only=bool(self.project_context.get("case_info", {}).get("radar_candidate")),
                    staged_local=bool(self.project_context.get("case_info", {}).get("automatic_build_requested")) and self.provider in {"ollama","local","auto"},
                    progress=self.signals.stage.emit,
                    seed_urls=[
                        source.get("url", "")
                        for source in self.project_context.get("sources", [])
                    ],
                ))
            saved = preserve_result(self.project_root, result)
            self.signals.completed.emit((self.project_root, result, str(saved)))
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class _MediaDownloadTask(_BackgroundTask):
    def __init__(
        self,
        project_root: str,
        url: str,
        asset_type: str,
    ):
        super().__init__()
        self.project_root = project_root
        self.url = url
        self.asset_type = asset_type

    def run(self):
        try:
            temp_dir = Path(self.project_root) / ".downloads"
            with SourceResearchEngine(
                cache_path=Path(self.project_root) / "research_cache.sqlite3",
                per_host_delay=0,
            ) as engine:
                downloaded = engine.download_media(
                    self.url,
                    temp_dir,
                    self.asset_type,
                    max_bytes=MAX_MEDIA_BYTES,
                )
            self.signals.completed.emit((self.project_root, self.url, self.asset_type, str(downloaded)))
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class _RenderPreviewTask(_BackgroundTask):
    def __init__(self, project_root: str, output_path: str):
        super().__init__()
        self.project_root = project_root
        self.output_path = output_path

    def run(self):
        try:
            project = Project.load(self.project_root)
            path = render_project(
                project,
                self.output_path,
                width=960,
                height=540,
                fps=24,
            )
            self.signals.completed.emit((self.project_root, path))
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class _YouTubeUploadTask(_BackgroundTask):
    def __init__(self, project_root, channel_id, metadata, thumbnail=None):
        super().__init__()
        self.project_root = project_root
        self.channel_id = channel_id
        self.metadata = metadata
        self.thumbnail = thumbnail

    def run(self):
        try:
            from delivery_auth import get_delivery_service
            from youtube_delivery import deliver_private
            project = Project.load(self.project_root)
            result = deliver_private(project, get_delivery_service(), self.channel_id,
                self.metadata, progress=self.signals.progress.emit, thumbnail=self.thumbnail)
            self.signals.completed.emit(result)
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class _DriveArchiveTask(_BackgroundTask):
    def __init__(self, project_root: str, rendered_path: str):
        super().__init__()
        self.project_root = project_root
        self.rendered_path = rendered_path

    def run(self):
        try:
            result = archive_episode_to_drive(
                self.project_root,
                self.rendered_path,
            )
            self.signals.completed.emit((self.project_root, result))
        except Exception as exc:
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")


class ProductionStudio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YouTube Production Studio")
        screen = QApplication.primaryScreen()
        available = screen.availableGeometry() if screen else None
        self.resize(min(1280, available.width() - 32), min(760, available.height() - 40)) if available else self.resize(1100, 720)
        self.setStyleSheet(APP_STYLESHEET)

        self.project = None
        self.selected_asset_id = None
        self.fetch_tasks = []
        self._auto_build_root = None
        self._pending_auto_build_root = None
        self.youtube_upload_progress = None
        self.drive_archive_progress = None
        self.fetch_pool = QThreadPool.globalInstance()

        self.media_player = QMediaPlayer()
        self.preview_audio_output = QAudioOutput(self)
        self.media_player.setAudioOutput(self.preview_audio_output)
        self.video_widget = QVideoWidget()

        self.central = QWidget()
        self.setCentralWidget(self.central)
        root_layout = QVBoxLayout(self.central)
        root_layout.setContentsMargins(18, 16, 18, 16)
        root_layout.setSpacing(12)

        quick_bar = QHBoxLayout()
        quick_bar.addWidget(QLabel("Optional quick draft:"))
        self.quick_prompt_input = QLineEdit()
        self.quick_prompt_input.setPlaceholderText(
            "Type any animated series or documentary case request here and press Enter..."
        )
        self.quick_prompt_input.returnPressed.connect(self._run_from_quick_bar)
        quick_bar.addWidget(self.quick_prompt_input, 1)
        quick_run_btn = QPushButton("Quick draft")
        quick_run_btn.setObjectName("optionalButton")
        quick_run_btn.clicked.connect(self._run_from_quick_bar)
        quick_bar.addWidget(quick_run_btn)
        radar_btn = QPushButton("Keyword radar")
        radar_btn.clicked.connect(self.start_keyword_radar)
        quick_bar.addWidget(radar_btn)
        fill_btn = QPushButton("Fill storyboard")
        fill_btn.clicked.connect(self.fill_storyboard)
        quick_bar.addWidget(fill_btn)
        fast_btn = QPushButton("Fast build")
        fast_btn.setObjectName("primaryButton")
        fast_btn.setToolTip("Footage first: up to three sources, concise local draft, private review.")
        fast_btn.clicked.connect(self.start_fast_build)
        quick_bar.addWidget(fast_btn)
        auto_btn = QPushButton("Deep investigation")
        auto_btn.setToolTip("Full research and documentary build using the current project.")
        auto_btn.setObjectName("primaryButton")
        auto_btn.clicked.connect(self.start_automatic_build)
        quick_bar.addWidget(auto_btn)
        urgent_btn = QPushButton("Urgent report")
        urgent_btn.clicked.connect(self.approve_urgent_report)
        quick_bar.addWidget(urgent_btn)
        root_layout.addLayout(quick_bar)

        # Always visible, outside both tabs and every scrolling workflow page.
        activity_row = QHBoxLayout()
        self.activity_label = QLabel("READY · Open a case or run Keyword Radar")
        self.activity_label.setObjectName("workflowRail")
        self.activity_label.setMinimumWidth(0)
        self.activity_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        activity_row.addWidget(self.activity_label, 1)
        self.activity_progress = QProgressBar()
        self.activity_progress.setRange(0, 0)
        self.activity_progress.setTextVisible(False)
        self.activity_progress.setFixedSize(80, 8)
        self.activity_progress.hide()
        activity_row.addWidget(self.activity_progress)
        details_btn = QPushButton("Job details")
        details_btn.clicked.connect(self.show_activity_details)
        activity_row.addWidget(details_btn)
        resume_btn = QPushButton("Recover research")
        resume_btn.clicked.connect(self.recover_research)
        activity_row.addWidget(resume_btn)
        root_layout.addLayout(activity_row)

        self.tabs = QTabWidget()
        root_layout.addWidget(self.tabs)

        editor_page = QScrollArea()
        editor_page.setWidgetResizable(True)
        editor_page.setFrameShape(QScrollArea.Shape.NoFrame)
        editor_content = QWidget()
        editor_page.setWidget(editor_content)
        self.editor_page = editor_page
        self.tabs.addTab(editor_page, "Timeline editor")
        self.main_layout = QVBoxLayout(editor_content)
        self.main_layout.setContentsMargins(14, 14, 14, 14)
        self.main_layout.setSpacing(12)

        top_row = QHBoxLayout()
        self.project_name_input = QLineEdit("my_first_project")
        top_row.addWidget(QLabel("Project"))
        top_row.addWidget(self.project_name_input)

        create_btn = QPushButton("Create Project")
        create_btn.clicked.connect(self.create_project)
        top_row.addWidget(create_btn)

        open_btn = QPushButton("Open Project")
        open_btn.clicked.connect(self.open_project)
        top_row.addWidget(open_btn)
        self.main_layout.addLayout(top_row)

        action_row = QHBoxLayout()

        add_video_btn = QPushButton("Add Video")
        add_video_btn.clicked.connect(lambda: self.add_asset("video"))
        action_row.addWidget(add_video_btn)

        add_image_btn = QPushButton("Add Image")
        add_image_btn.clicked.connect(lambda: self.add_asset("image"))
        action_row.addWidget(add_image_btn)

        add_audio_btn = QPushButton("Add Audio")
        add_audio_btn.clicked.connect(lambda: self.add_asset("audio"))
        action_row.addWidget(add_audio_btn)

        capcut_narration_btn = QPushButton("Import CapCut scene clips")
        capcut_narration_btn.clicked.connect(self.import_capcut_scene_clips)
        action_row.addWidget(capcut_narration_btn)

        record_btn = QPushButton("Record Narration")
        record_btn.clicked.connect(self.record_narration)
        action_row.addWidget(record_btn)

        subtitles_btn = QPushButton("Review / Edit Captions")
        subtitles_btn.clicked.connect(self.generate_subtitles)
        action_row.addWidget(subtitles_btn)

        render_btn = QPushButton("Render")
        render_btn.clicked.connect(self.render_video)
        action_row.addWidget(render_btn)

        preview_btn = QPushButton("Preview Selected")
        preview_btn.clicked.connect(self.preview_selected)
        action_row.addWidget(preview_btn)

        upload_btn = QPushButton("Upload to YouTube")
        upload_btn.clicked.connect(self.upload_video)
        action_row.addWidget(upload_btn)

        self.main_layout.addLayout(action_row)

        content_row = QHBoxLayout()

        assets_box = QWidget()
        assets_layout = QVBoxLayout(assets_box)
        assets_layout.addWidget(QLabel("Authorized episode assets"))
        self.media_drop_area = MediaDropArea()
        self.media_drop_area.files_dropped.connect(self.add_dropped_media)
        assets_layout.addWidget(self.media_drop_area)
        self.assets_list = QListWidget()
        self.assets_list.itemClicked.connect(self.on_asset_selected)
        assets_layout.addWidget(self.assets_list)
        review_asset_btn = QPushButton("Review selected asset for release")
        review_asset_btn.clicked.connect(self.review_selected_asset_release)
        assets_layout.addWidget(review_asset_btn)
        content_row.addWidget(assets_box, 1)

        timeline_box = QWidget()
        timeline_layout = QVBoxLayout(timeline_box)
        timeline_layout.addWidget(QLabel("Timeline"))
        self.timeline_table = QTableWidget(0, 4)
        self.timeline_table.setHorizontalHeaderLabels(["Asset", "Role", "Start (s)", "Duration (s)"])
        self.timeline_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.timeline_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        timeline_layout.addWidget(self.timeline_table)

        add_timeline_btn = QPushButton("Add Selected Asset to Timeline")
        add_timeline_btn.clicked.connect(self.add_selected_asset_to_timeline)
        timeline_layout.addWidget(add_timeline_btn)

        remove_timeline_btn = QPushButton("Remove Selected Timeline Row")
        remove_timeline_btn.clicked.connect(self.remove_selected_timeline_row)
        timeline_layout.addWidget(remove_timeline_btn)

        content_row.addWidget(timeline_box, 2)
        self.main_layout.addLayout(content_row)

        lower_layout = QHBoxLayout()

        self.script_box = QTextEdit()
        self.script_box.setPlaceholderText("Paste your script here...")
        lower_layout.addWidget(self.script_box, 2)

        preview_container = QWidget()
        preview_panel = QVBoxLayout(preview_container)
        preview_panel.addWidget(self.video_widget)
        lower_layout.addWidget(preview_container, 1)

        self.main_layout.addLayout(lower_layout)

        self.status = QTextEdit()
        self.status.setReadOnly(True)
        self.status.setMinimumHeight(65)
        self.status.setMaximumHeight(130)
        self.main_layout.addWidget(self.status)
        self._build_research_tab()
        self._active_since = None
        self.activity_timer = QTimer(self)
        self.activity_timer.timeout.connect(self.refresh_activity)
        self.activity_timer.start(500)
        self.refresh_activity()
        self.tabs.setCurrentIndex(1)
        self.ai_instruction_input.setFocus()

    def log(self, msg: str):
        self.status.append(msg)

    def refresh_activity(self):
        active = [task for task in self.fetch_tasks if getattr(task, "signals", None) is not None]
        detail = self.research_status.text()
        if active:
            if self._active_since is None:
                self._active_since = time.monotonic()
            elapsed = int(time.monotonic() - self._active_since)
            prefix = f"WORKING · {elapsed // 60:02d}:{elapsed % 60:02d} · "
            self.activity_progress.show()
        else:
            self._active_since = None
            prefix = "STATUS · "
            self.activity_progress.hide()
        compact = " ".join(detail.split())
        self.activity_label.setToolTip(detail)
        self.activity_label.setText(self.activity_label.fontMetrics().elidedText(
            prefix + compact, Qt.TextElideMode.ElideRight, max(100, self.activity_label.width() - 38)))

    def show_activity_details(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("JiN-Xd · Job details")
        dialog.resize(700, 440)
        layout = QVBoxLayout(dialog)
        detail = QTextEdit()
        detail.setReadOnly(True)
        detail.setPlainText(self.research_status.text() + "\n\n" + self.status.toPlainText())
        layout.addWidget(detail)
        close = QPushButton("Close")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.exec()

    def update_workflow_stepper(self, *_):
        index = self.workflow_stack.currentIndex()
        title, why = self.workflow_steps[index]
        self.workflow_step_label.setText(title)
        self.workflow_why_label.setText(f"WHY THIS STEP MATTERS\n{why}")
        self.workflow_back_btn.setEnabled(index > 0)
        if index == len(self.workflow_steps) - 1:
            self.workflow_next_btn.setText("Open timeline editor →")
        else:
            next_title = self.workflow_steps[index + 1][0].split("·", 1)[-1].strip()
            self.workflow_next_btn.setText(f"Next: {next_title} →")

    def previous_workflow_step(self):
        index = self.workflow_stack.currentIndex()
        if index > 0:
            self.workflow_stack.setCurrentIndex(index - 1)

    def next_workflow_step(self):
        index = self.workflow_stack.currentIndex()
        if index < len(self.workflow_steps) - 1:
            self.workflow_stack.setCurrentIndex(index + 1)
        else:
            self.tabs.setCurrentWidget(self.editor_page)

    def _build_research_tab(self):
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(10, 10, 10, 10)
        page_layout.setSpacing(10)
        self.tabs.addTab(page, "Episode workflow")

        self.workflow_steps = [
            (
                "STEP 01 OF 06 · CASE DETAILS",
                "Create or open a project, then capture the case name, episode title, outcome, "
                "and target runtime. This gives every later search and scene a clear purpose.",
            ),
            (
                "STEP 02 OF 06 · FIND SOURCES",
                "Search public archives and reporting for leads. Results are not proof, and "
                "a public link does not grant media reuse rights.",
            ),
            (
                "STEP 03 OF 06 · VERIFY SOURCES",
                "A link check only tests whether a page responds. Open primary records and "
                "fact-check claims yourself. Dropped links are added as citations only.",
            ),
            (
                "STEP 04 OF 06 · DRAFT THE EPISODE",
                "Use the selected AI provider to turn reviewed research into a scene outline. "
                "Treat every generated fact and citation as a draft that needs checking.",
            ),
            (
                "STEP 05 OF 06 · REVIEW SCENES",
                "Check narration, evidence pauses, timing, assets, and rights before assembling "
                "the scene timeline.",
            ),
            (
                "STEP 06 OF 06 · EXPORT",
                "Create the blueprint and narration files. Final cleanup is optional and only "
                "removes app-managed copies after you confirm.",
            ),
        ]
        self.workflow_step_label = QLabel()
        self.workflow_step_label.setObjectName("workflowStepLabel")
        page_layout.addWidget(self.workflow_step_label)
        self.workflow_why_label = QLabel()
        self.workflow_why_label.setObjectName("workflowWhy")
        self.workflow_why_label.setWordWrap(True)
        page_layout.addWidget(self.workflow_why_label)

        self.workflow_stack = QStackedWidget()
        self.workflow_step_layouts = []
        for _ in self.workflow_steps:
            step_page = QWidget()
            step_page_layout = QVBoxLayout(step_page)
            step_page_layout.setContentsMargins(0, 0, 0, 0)
            step_scroll = QScrollArea()
            step_scroll.setWidgetResizable(True)
            step_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
            step_content = QWidget()
            step_layout = QVBoxLayout(step_content)
            step_layout.setContentsMargins(8, 8, 8, 8)
            step_layout.setSpacing(10)
            step_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            step_scroll.setWidget(step_content)
            step_page_layout.addWidget(step_scroll)
            self.workflow_stack.addWidget(step_page)
            self.workflow_step_layouts.append(step_layout)
        # The status text is mirrored in the persistent top activity rail.
        self.research_status = QLabel(
            "Ready to research. Retrieved links require review.", self)
        self.research_status.hide()

        nav_row = QHBoxLayout()
        self.workflow_back_btn = QPushButton("← Previous step")
        self.workflow_back_btn.setObjectName("stepBackButton")
        self.workflow_back_btn.clicked.connect(self.previous_workflow_step)
        nav_row.addWidget(self.workflow_back_btn)
        nav_row.addStretch(1)
        self.workflow_next_btn = QPushButton()
        self.workflow_next_btn.setObjectName("stepNextButton")
        self.workflow_next_btn.clicked.connect(self.next_workflow_step)
        nav_row.addWidget(self.workflow_next_btn)
        page_layout.addLayout(nav_row)
        page_layout.addWidget(self.workflow_stack, 1)
        self.workflow_stack.currentChanged.connect(self.update_workflow_stepper)
        self.update_workflow_stepper()

        (
            case_layout,
            search_step_layout,
            ledger_step_layout,
            draft_step_layout,
            scenes_step_layout,
            export_step_layout,
        ) = self.workflow_step_layouts

        case_group = QGroupBox("01 · Case and episode")
        case_group.setObjectName("stepCaseCard")
        case_group.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        case_form = QFormLayout(case_group)
        case_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        case_form.setFormAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        case_form.setVerticalSpacing(9)
        self.case_name_input = QLineEdit()
        self.episode_name_input = QLineEdit()
        self.case_status_input = QLineEdit()
        self.outcome_input = QLineEdit()
        self.target_minutes_input = QDoubleSpinBox()
        self.target_minutes_input.setRange(1, 180)
        self.target_minutes_input.setValue(30)
        self.target_minutes_input.setSuffix(" minutes")
        self.research_notes_input = QTextEdit()
        self.research_notes_input.setMaximumHeight(80)
        case_form.addRow("Case name", self.case_name_input)
        case_form.addRow("Episode name", self.episode_name_input)
        case_form.addRow("Case status", self.case_status_input)
        case_form.addRow("Outcome / sentencing", self.outcome_input)
        case_form.addRow("Target runtime", self.target_minutes_input)
        case_form.addRow("Research notes", self.research_notes_input)
        case_layout.addWidget(case_group)

        project_actions = QHBoxLayout()
        create_case_project_btn = QPushButton("Create project from episode name")
        create_case_project_btn.setObjectName("stepCaseButton")
        create_case_project_btn.clicked.connect(self.create_project_from_case)
        project_actions.addWidget(create_case_project_btn)
        open_case_project_btn = QPushButton("Open existing project…")
        open_case_project_btn.setObjectName("optionalButton")
        open_case_project_btn.clicked.connect(self.open_project)
        project_actions.addWidget(open_case_project_btn)
        case_layout.addLayout(project_actions)
        save_case_btn = QPushButton("01 · Save case details")
        save_case_btn.setObjectName("stepCaseButton")
        save_case_btn.clicked.connect(self.save_case_details)
        case_layout.addWidget(save_case_btn)

        search_group = QGroupBox("02 · Find public sources")
        search_group.setObjectName("stepSourcesCard")
        search_layout = QVBoxLayout(search_group)
        self.source_link_drop_area = SourceLinkDropArea()
        self.source_link_drop_area.links_dropped.connect(self.add_dropped_source_links)
        search_layout.addWidget(self.source_link_drop_area)
        search_row = QHBoxLayout()
        self.archive_query_input = QLineEdit()
        self.archive_query_input.setPlaceholderText("Search case name, court, agency, or topic")
        search_row.addWidget(self.archive_query_input)
        search_all_btn = QPushButton("02 · Search all sources")
        search_all_btn.setObjectName("stepSearchButton")
        search_all_btn.clicked.connect(self.search_all_registries)
        search_row.addWidget(search_all_btn)
        search_layout.addLayout(search_row)
        collect_sources_btn = QPushButton(
            "02 · Collect + check links + add sources automatically"
        )
        collect_sources_btn.setObjectName("stepSearchButton")
        collect_sources_btn.clicked.connect(self.collect_check_add_sources)
        search_layout.addWidget(collect_sources_btn)

        provider_search_row = QHBoxLayout()
        search_btn = QPushButton("02 · Internet Archive")
        search_btn.setObjectName("sourceSearchButton")
        search_btn.clicked.connect(self.search_archive)
        provider_search_row.addWidget(search_btn)
        muckrock_search_btn = QPushButton("02 · MuckRock")
        muckrock_search_btn.setObjectName("sourceSearchButton")
        muckrock_search_btn.clicked.connect(self.search_muckrock)
        provider_search_row.addWidget(muckrock_search_btn)
        documentcloud_search_btn = QPushButton("02 · DocumentCloud")
        documentcloud_search_btn.setObjectName("sourceSearchButton")
        documentcloud_search_btn.clicked.connect(self.search_documentcloud)
        provider_search_row.addWidget(documentcloud_search_btn)
        gdelt_search_btn = QPushButton("02 · GDELT News")
        gdelt_search_btn.setObjectName("sourceSearchButton")
        gdelt_search_btn.clicked.connect(self.search_gdelt)
        provider_search_row.addWidget(gdelt_search_btn)
        search_layout.addLayout(provider_search_row)
        self.archive_results = QListWidget()
        search_layout.addWidget(self.archive_results)
        add_result_btn = QPushButton("02 · Add selected result to source ledger")
        add_result_btn.setObjectName("stepAddButton")
        add_result_btn.clicked.connect(self.add_search_result_source)
        search_layout.addWidget(add_result_btn)
        self.archive_results.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        fetch_result_btn = QPushButton("02 · Fetch and inspect selected source")
        fetch_result_btn.clicked.connect(self.fetch_selected_source)
        search_layout.addWidget(fetch_result_btn)
        summarize_btn = QPushButton("Optional · Summarize selected sources with AI")
        summarize_btn.setObjectName("optionalButton")
        summarize_btn.clicked.connect(self.summarize_selected_sources)
        search_layout.addWidget(summarize_btn)
        download_media_btn = QPushButton("Optional · Download media (confirm rights)")
        download_media_btn.setObjectName("optionalButton")
        download_media_btn.clicked.connect(self.download_authorized_media)
        search_layout.addWidget(download_media_btn)
        search_step_layout.addWidget(search_group)

        source_group = QGroupBox("03 · Source ledger and verification")
        source_group.setObjectName("stepLedgerCard")
        source_layout = QVBoxLayout(source_group)
        manual_source_form = QFormLayout()
        self.source_title_input = QLineEdit()
        self.source_url_input = QLineEdit()
        self.source_publisher_input = QLineEdit()
        self.source_notes_input = QLineEdit()
        manual_source_form.addRow("Title", self.source_title_input)
        manual_source_form.addRow("Direct URL", self.source_url_input)
        manual_source_form.addRow("Publisher / court / agency", self.source_publisher_input)
        manual_source_form.addRow("Citation / claim notes", self.source_notes_input)
        source_layout.addLayout(manual_source_form)
        source_actions = QHBoxLayout()
        add_source_btn = QPushButton("03 · Add manual source link")
        add_source_btn.setObjectName("stepAddButton")
        add_source_btn.clicked.connect(self.add_manual_source)
        source_actions.addWidget(add_source_btn)
        verify_source_btn = QPushButton("03 · Mark selected claims fact-checked")
        verify_source_btn.setObjectName("stepVerifyButton")
        verify_source_btn.clicked.connect(self.verify_selected_sources)
        source_actions.addWidget(verify_source_btn)
        source_layout.addLayout(source_actions)
        self.sources_list = QListWidget()
        self.sources_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self.sources_list.setMaximumHeight(115)
        source_layout.addWidget(self.sources_list)
        ledger_step_layout.addWidget(source_group)

        ai_group = QGroupBox("04 · Generate story draft")
        ai_group.setObjectName("stepDraftCard")
        ai_layout = QVBoxLayout(ai_group)
        ai_provider_row = QHBoxLayout()
        self.ai_provider_selector = QComboBox()
        self.ai_provider_selector.addItem("Auto / Local Ollama (No Key)", "auto")
        self.ai_provider_selector.addItem("Built-in templates (No Key)", "builtin")
        self.ai_provider_selector.addItem("OpenAI / ChatGPT API", "openai")
        self.ai_provider_selector.addItem("Google Gemini API", "gemini")
        self.ai_provider_selector.addItem("Ollama local model (No API Key)", "ollama")
        configured_provider = os.environ.get("AI_PROVIDER", "auto").strip().lower()
        provider_index = self.ai_provider_selector.findData(configured_provider)
        if provider_index >= 0:
            self.ai_provider_selector.setCurrentIndex(provider_index)
        ai_provider_row.addWidget(self.ai_provider_selector)
        self.configure_key_btn = QPushButton("Set API key securely…")
        self.configure_key_btn.clicked.connect(self.configure_ai_api_key)
        ai_provider_row.addWidget(self.configure_key_btn)
        ai_layout.addLayout(ai_provider_row)

        ai_prompt_row = QHBoxLayout()
        self.ai_instruction_input = QLineEdit()
        self.ai_instruction_input.setPlaceholderText("Describe the case and story focus...")
        ai_prompt_row.addWidget(self.ai_instruction_input, 1)
        research_draft_btn = QPushButton("04 · Generate episode draft")
        research_draft_btn.setObjectName("stepDraftButton")
        research_draft_btn.clicked.connect(self.research_and_build_episode)
        ai_prompt_row.addWidget(research_draft_btn)
        self.ai_instruction_input.returnPressed.connect(self.research_and_build_episode)
        research_draft_btn.setDefault(True)
        ai_layout.addLayout(ai_prompt_row)

        export_capcut_btn = QPushButton("Optional · Export CapCut narration")
        export_capcut_btn.setObjectName("optionalButton")
        export_capcut_btn.clicked.connect(self.export_capcut_scripts)
        ai_layout.addWidget(export_capcut_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        self.ai_provider_help = QLabel()
        self.ai_provider_help.setWordWrap(True)
        self.ai_provider_selector.currentIndexChanged.connect(self._update_ai_provider_help)
        self._update_ai_provider_help()
        ai_layout.addWidget(self.ai_provider_help)
        draft_step_layout.addWidget(ai_group)

        scene_group = QGroupBox("05 · Review scenes and timing")
        scene_group.setObjectName("stepScenesCard")
        scene_layout = QVBoxLayout(scene_group)
        scene_form = QFormLayout()
        self.scene_title_input = QLineEdit()
        self.scene_duration_input = QDoubleSpinBox()
        self.scene_duration_input.setRange(1, 3600)
        self.scene_duration_input.setValue(60)
        self.scene_duration_input.setSuffix(" seconds")
        self.scene_narration_input = QTextEdit()
        self.scene_narration_input.setMaximumHeight(72)
        self.scene_speaker_selector = QComboBox()
        for speaker in ("Karma", "Anon", "Justice"):
            self.scene_speaker_selector.addItem(speaker, speaker.lower())
        self.scene_section_selector = QComboBox()
        self.scene_section_selector.addItem("Host conversation", "host_exchange")
        self.scene_section_selector.addItem("Why watch — 30-second case hook", "why_watch_hook")
        self.scene_section_selector.addItem("Recognition — before the investigation", "recognition")
        self.scene_section_selector.addItem("Case breakdown", "case_breakdown")
        self.scene_section_selector.addItem("Evidence / pause", "evidence_pause")
        self.scene_section_selector.addItem("Victim tribute", "victim_tribute")
        self.scene_section_selector.addItem("Side of the badge — documented human impact", "badge_impact")
        self.scene_section_selector.addItem("Channel, Tracker and Terminal — editorial context", "channel_context")
        self.scene_section_selector.addItem("Closing action and support resources", "closing_resources")
        self.scene_dialogue_input = QTextEdit()
        self.scene_dialogue_input.setMaximumHeight(100)
        self.scene_dialogue_input.setPlaceholderText(
            "One turn per line, for example:\n"
            "Karma: The report says...\n"
            "Anon: What does the footage show?\n"
            "Justice: Let's separate the claim from the finding."
        )
        self.scene_cue_input = QLineEdit()
        self.scene_notes_input = QLineEdit()
        scene_form.addRow("Scene title", self.scene_title_input)
        scene_form.addRow("Duration", self.scene_duration_input)
        scene_form.addRow("Episode segment", self.scene_section_selector)
        scene_form.addRow("Host speaking", self.scene_speaker_selector)
        scene_form.addRow("Single-speaker text (if no dialogue)", self.scene_narration_input)
        scene_form.addRow("Conversational dialogue turns", self.scene_dialogue_input)
        scene_form.addRow("Evidence / pause cue", self.scene_cue_input)
        scene_form.addRow("Notes", self.scene_notes_input)
        self.scene_gap_mode_check = QCheckBox(
            "Use verified-source anonymous silhouette if no suitable case footage exists"
        )
        scene_form.addRow("Missing-footage mode", self.scene_gap_mode_check)
        scene_layout.addLayout(scene_form)
        scene_actions = QHBoxLayout()
        add_scene_btn = QPushButton("Add scene")
        add_scene_btn.clicked.connect(self.add_scene)
        scene_actions.addWidget(add_scene_btn)
        remove_scene_btn = QPushButton("Remove selected scene")
        remove_scene_btn.clicked.connect(self.remove_scene)
        scene_actions.addWidget(remove_scene_btn)
        timeline_btn = QPushButton("05 · Build timeline from reviewed scenes")
        timeline_btn.setObjectName("stepTimelineButton")
        timeline_btn.clicked.connect(self.add_scenes_to_timeline)
        scene_actions.addWidget(timeline_btn)
        jinxd_btn = QPushButton("Apply JiN-Xd V13.6 production sequence")
        jinxd_btn.setObjectName("stepTimelineButton")
        jinxd_btn.clicked.connect(self.apply_jinxd_production)
        scene_actions.addWidget(jinxd_btn)
        scene_layout.addLayout(scene_actions)
        self.scenes_table = QTableWidget(0, 7)
        self.scenes_table.setHorizontalHeaderLabels(
            [
                "Scene", "Start", "Duration", "Segment", "Asset",
                "Evidence / pause cue", "Host dialogue / narration",
            ]
        )
        self.scenes_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.scenes_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        scene_layout.addWidget(self.scenes_table)
        scenes_step_layout.addWidget(scene_group)
        media_panel_btn = QPushButton("05 · Open the media drop panel in Timeline editor")
        media_panel_btn.setObjectName("stepTimelineButton")
        media_panel_btn.clicked.connect(
            lambda: self.tabs.setCurrentWidget(self.editor_page)
        )
        scenes_step_layout.addWidget(media_panel_btn)

        export_group = QGroupBox("06 · Export and finish")
        export_group.setObjectName("stepExportCard")
        final_row = QHBoxLayout(export_group)
        pdf_btn = QPushButton("06 · Export episode blueprint PDF")
        pdf_btn.setObjectName("stepExportButton")
        pdf_btn.clicked.connect(self.export_episode_blueprint)
        final_row.addWidget(pdf_btn)
        cleanup_btn = QPushButton("Optional · Finalize and remove working copies")
        cleanup_btn.setObjectName("optionalButton")
        cleanup_btn.clicked.connect(self.finalize_and_cleanup)
        final_row.addWidget(cleanup_btn)
        delivery_btn = QPushButton("Delivery status")
        delivery_btn.clicked.connect(self.show_delivery_status)
        final_row.addWidget(delivery_btn)
        export_step_layout.addWidget(export_group)

    def load_case_fields(self):
        if self.project is None:
            return
        info = self.project.case_info
        self.case_name_input.setText(info.get("case_name", self.project.name))
        self.episode_name_input.setText(info.get("episode_name", self.project.name))
        self.case_status_input.setText(info.get("case_status", ""))
        self.outcome_input.setText(info.get("outcome", ""))
        self.target_minutes_input.setValue(self.project.target_duration / 60)
        self.research_notes_input.setPlainText(info.get("research_notes", ""))

    def configure_ai_api_key(self):
        provider = self.ai_provider_selector.currentData()
        provider_name = {
            "openai": "OpenAI",
            "gemini": "Google Gemini",
        }.get(provider)
        if provider_name is None:
            return
        api_key, ok = QInputDialog.getText(
            self,
            f"Set {provider_name} API key",
            f"Enter the {provider_name} API key. It will be stored in macOS Keychain, "
            "not in the project or chat:",
            QLineEdit.EchoMode.Password,
        )
        if not ok or not api_key.strip():
            return
        try:
            store_api_key(provider, api_key)
        except (ValueError, CredentialStoreError) as exc:
            QMessageBox.warning(self, "Could not store API key", str(exc))
            return
        self.research_status.setText(
            f"{provider_name} API key saved securely. You can now run the episode workflow."
        )
        self.log(self.research_status.text())

    def _update_ai_provider_help(self):
        provider = self.ai_provider_selector.currentData()
        self.configure_key_btn.setEnabled(provider in {"openai", "gemini"})
        if provider == "ollama":
            self.ai_provider_help.setText(
                "Ollama runs a real generative model locally and needs no API key. Install Ollama, "
                "then run `ollama pull qwen3:4b`; start Ollama before using this option. This larger "
                "model needs more memory and may be slow on this Mac; use OLLAMA_MODEL=qwen3:0.6b "
                "if it struggles. Retrieved source text is sent to the local Ollama process; registry "
                "searches still contact public source websites."
            )
        elif provider == "auto":
            self.ai_provider_help.setText(
                "Auto uses local Ollama only. It will never silently charge a cloud AI provider."
            )
        else:
            self.ai_provider_help.setText(
                "OpenAI/Gemini API access requires a provider key; consumer subscriptions do not "
                "include API access. Set it securely in macOS Keychain. Retrieved source text is sent "
                "to the selected provider. Output is an unverified draft; review every claim and citation."
            )
        self.ai_provider_help.setText(
            self.ai_provider_help.text()
            + " Export numbered narration chunks for CapCut TTS (≤500 characters each), then import "
            "matching audio files to time and place them. Research searches sources and links only; "
            "it never downloads footage."
        )

    def save_case_details(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        self.project.update_case_info(
            case_name=self.case_name_input.text().strip() or self.project.name,
            episode_name=self.episode_name_input.text().strip() or self.project.name,
            case_status=self.case_status_input.text().strip(),
            outcome=self.outcome_input.text().strip(),
            research_notes=self.research_notes_input.toPlainText().strip(),
        )
        self.project.target_duration = self.target_minutes_input.value() * 60
        self.project.script = self.script_box.toPlainText()
        self.project.save()
        self.log("Saved case and episode details.")

    def create_project_from_case(self):
        project_name = self.episode_name_input.text().strip() or self.case_name_input.text().strip()
        project_name = re.sub(r"[^A-Za-z0-9._-]+", "_", project_name).strip("._-")
        if not project_name:
            QMessageBox.warning(
                self,
                "Missing episode name",
                "Enter an episode or case name before creating the project.",
            )
            return
        entered_details = (
            self.case_name_input.text(),
            self.episode_name_input.text(),
            self.case_status_input.text(),
            self.outcome_input.text(),
            self.research_notes_input.toPlainText(),
            self.target_minutes_input.value(),
        )
        self.project_name_input.setText(project_name[:80])
        self.create_project()
        if self.project is not None and self.project.name == project_name[:80]:
            (
                case_name,
                episode_name,
                case_status,
                outcome,
                research_notes,
                target_minutes,
            ) = entered_details
            self.case_name_input.setText(case_name)
            self.episode_name_input.setText(episode_name)
            self.case_status_input.setText(case_status)
            self.outcome_input.setText(outcome)
            self.research_notes_input.setPlainText(research_notes)
            self.target_minutes_input.setValue(target_minutes)

    def add_dropped_source_links(self, urls: list[str]):
        if self.project is None:
            self.research_status.setText(
                "Create or open a project first. The dropped links were not added."
            )
            QMessageBox.warning(
                self,
                "No project",
                "Create or open a project first, then drop the source links again.",
            )
            return

        known_urls = {source.get("url") for source in self.project.sources}
        added = 0
        for url in urls:
            if url in known_urls:
                continue
            parsed = urlsplit(url)
            path_title = Path(unquote(parsed.path)).name
            title = (path_title or parsed.hostname or parsed.netloc).replace("_", " ").replace("-", " ")
            try:
                self.project.add_source(
                    title=title,
                    url=url,
                    publisher=parsed.hostname or parsed.netloc,
                    source_type="dropped_link",
                    notes="Added by drag and drop; verify the source and claims before citing.",
                )
            except ValueError as exc:
                self.log(f"Skipped dropped source link {url}: {exc}")
                continue
            known_urls.add(url)
            added += 1

        self.project.save()
        self.refresh_sources()
        self.workflow_stack.setCurrentIndex(2)
        if added:
            self.research_status.setText(
                f"Added {added} source link(s) to the ledger. No pages or media were downloaded."
            )
        else:
            self.research_status.setText(
                "No new source links added; those links are already in the ledger."
            )

    def search_archive(self):
        self.run_registry_search("internet_archive", "Internet Archive")

    def search_muckrock(self):
        self.run_registry_search("muckrock", "MuckRock")

    def search_documentcloud(self):
        self.run_registry_search("documentcloud", "DocumentCloud")

    def search_gdelt(self):
        self.run_registry_search("gdelt", "GDELT News")

    def search_all_registries(self):
        self.run_registry_search("all", "all public sources")

    def collect_check_add_sources(self):
        query = self.archive_query_input.text().strip()
        if not query:
            QMessageBox.warning(self, "No search term", "Enter a search term first.")
            return
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        project_root = str(Path(self.project.root).resolve())
        task = _CollectAndCheckTask(
            project_root,
            query,
            str(Path(project_root) / "research_cache.sqlite3"),
        )
        task.signals.completed.connect(self.finish_collect_check_add_sources)
        task.signals.failed.connect(self.show_fetch_error)
        task.signals.completed.connect(lambda _: self._release_fetch_task(task))
        task.signals.failed.connect(lambda _: self._release_fetch_task(task))
        self.fetch_tasks.append(task)
        self.research_status.setText(
            "Searching public registries, checking link availability, and adding sources "
            "in the background. Claims remain unverified."
        )
        self.fetch_pool.start(task)

    def finish_collect_check_add_sources(self, completed):
        project_root, report, checks = completed
        self.show_registry_results(("all", report))
        if self.project is None or str(Path(self.project.root).resolve()) != project_root:
            self.research_status.setText(
                "Collection finished, but the project changed before results could be added. "
                "Run the collection again in the intended project."
            )
            return

        checks_by_url = {check["url"]: check for check in checks}
        sources_by_url = {source.get("url"): source for source in self.project.sources}
        added = 0
        already_present = 0
        for result in report.sources:
            record = asdict(result)
            check = checks_by_url.get(record["url"], {})
            existing = sources_by_url.get(record["url"])
            if existing is not None:
                self._apply_link_check(existing, check)
                already_present += 1
            else:
                source = self._add_search_result_to_ledger(record)
                self._apply_link_check(source, check)
                sources_by_url[record["url"]] = source
                added += 1

        self.project.save()
        self.refresh_sources()
        self.workflow_stack.setCurrentIndex(2)
        available = sum(check.get("status") == "available" for check in checks)
        not_found = sum(check.get("status") == "not_found" for check in checks)
        manual = len(checks) - available - not_found
        errors = "; ".join(
            f"{provider}: {message}"
            for provider, message in report.provider_errors.items()
        )
        self.research_status.setText(
            f"Collected {len(report.sources)} result(s): added {added}, "
            f"already present {already_present}. Link check: {available} responded, "
            f"{not_found} not found, {manual} need manual checking. "
            "No claims were marked fact-checked."
            + (f" Search warning: {errors}" if errors else "")
        )

    def run_registry_search(self, provider: str, display_name: str):
        query = self.archive_query_input.text().strip()
        if not query:
            QMessageBox.warning(self, "No search term", "Enter a search term first.")
            return
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        task = _RegistrySearchTask(
            provider,
            query,
            str(Path(self.project.root) / "research_cache.sqlite3"),
        )
        task.signals.completed.connect(self.show_registry_results)
        task.signals.failed.connect(self.show_fetch_error)
        task.signals.completed.connect(lambda _: self._release_fetch_task(task))
        task.signals.failed.connect(lambda _: self._release_fetch_task(task))
        self.fetch_tasks.append(task)
        self.research_status.setText(f"Searching {display_name} in the background...")
        self.fetch_pool.start(task)

    def show_registry_results(self, completed):
        provider, report = completed
        self.archive_results.clear()
        for source in report.sources:
            result = asdict(source)
            item = QListWidgetItem(
                f"[{source.source_type}] {source.title} | {source.publisher} | "
                f"{source.published_at}\n{source.url}"
            )
            item.setData(Qt.ItemDataRole.UserRole, result)
            self.archive_results.addItem(item)
        name = {
            "all": "public sources",
            "internet_archive": "Internet Archive",
            "muckrock": "MuckRock",
            "documentcloud": "DocumentCloud",
            "gdelt": "GDELT News",
        }.get(provider, provider)
        errors = "; ".join(f"{key}: {value}" for key, value in report.provider_errors.items())
        self.research_status.setText(
            f"Found {len(report.sources)} {name} record(s)."
            + (f" Search warning: {errors}" if errors else "")
        )

    def add_search_result_source(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        items = self.archive_results.selectedItems()
        if not items:
            QMessageBox.warning(self, "No result selected", "Select one or more search results.")
            return
        added = 0
        for item in items:
            result = item.data(Qt.ItemDataRole.UserRole)
            if self._add_search_result_to_ledger(result) is not None:
                added += 1
        self.project.save()
        self.refresh_sources()
        self.research_status.setText(
            f"Added {added} source link(s). Link availability and claim verification "
            "have not been checked automatically."
        )

    def _add_search_result_to_ledger(self, result):
        if any(source.get("url") == result["url"] for source in self.project.sources):
            return None
        source_type = result.get("source_type", "Internet Archive")
        notes = f"{source_type} search result. Review the record and verify claims before citing."
        if result.get("date"):
            notes += f" Record date: {result['date']}."
        if result.get("mediatype"):
            notes += f" Status/media type: {result['mediatype']}."
        if source_type == "MuckRock":
            notes += " This public-search result is a research lead; open it and verify the underlying record."
            if result.get("mediatype") == "FOIA request":
                notes += " Review any released documents before citing."
        elif source_type == "DocumentCloud":
            notes += " Review the document and its source/terms before citing or reusing its contents."
        elif source_type == "GDELT News":
            notes += " GDELT indexes news coverage; use primary court or agency records to verify factual claims."
        else:
            notes += " Verify reuse rights before using linked media."
        source = self.project.add_source(
            title=result["title"],
            url=result["url"],
            publisher=result.get("publisher", ""),
            source_type=source_type,
            notes=notes,
        )
        return source

    @staticmethod
    def _apply_link_check(source, check):
        if not check:
            return
        source["link_check_status"] = check.get("status", "check_manually")
        source["link_check_http_status"] = check.get("http_status", 0)
        source["link_checked_at"] = check.get("checked_at", "")
        source["link_check_note"] = check.get("detail", "")

    def fetch_selected_source(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        selected_results = self.archive_results.selectedItems()
        if selected_results:
            result = selected_results[0].data(Qt.ItemDataRole.UserRole)
        else:
            selected_sources = self.sources_list.selectedItems()
            source_id = (
                selected_sources[0].data(Qt.ItemDataRole.UserRole)
                if selected_sources else None
            )
            result = next(
                (source for source in self.project.sources if source["id"] == source_id),
                None,
            )
        if result is None or not result.get("url"):
            QMessageBox.warning(
                self,
                "No source selected",
                "Select a search result or a source-ledger entry with a URL.",
            )
            return
        task = _FetchSourceTask(
            result["url"],
            str(Path(self.project.root) / "research_cache.sqlite3"),
        )
        task.signals.completed.connect(self.show_fetched_source)
        task.signals.failed.connect(self.show_fetch_error)
        task.signals.completed.connect(lambda _: self._release_fetch_task(task))
        task.signals.failed.connect(lambda _: self._release_fetch_task(task))
        self.fetch_tasks.append(task)
        self.research_status.setText("Fetching source text and parsing available tables...")
        self.fetch_pool.start(task)

    def summarize_selected_sources(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        selected_results = self.archive_results.selectedItems()
        if selected_results:
            urls = [
                item.data(Qt.ItemDataRole.UserRole).get("url", "")
                for item in selected_results
            ]
        else:
            selected_sources = self.sources_list.selectedItems()
            source_ids = {
                item.data(Qt.ItemDataRole.UserRole)
                for item in selected_sources
            }
            urls = [
                source.get("url", "")
                for source in self.project.sources
                if source.get("id") in source_ids
            ]
        urls = [url for url in urls if url]
        if not urls:
            QMessageBox.warning(self, "No source URLs", "Selected results have no usable links.")
            return
        task = _SummaryTask(
            urls,
            str(Path(self.project.root) / "research_cache.sqlite3"),
            question="Summarize the relevant facts, source disagreements, and unresolved questions.",
            provider=self.ai_provider_selector.currentData(),
        )
        task.signals.completed.connect(self.show_research_summary)
        task.signals.failed.connect(self.show_fetch_error)
        task.signals.completed.connect(lambda _: self._release_fetch_task(task))
        task.signals.failed.connect(lambda _: self._release_fetch_task(task))
        self.fetch_tasks.append(task)
        self.research_status.setText("Fetching selected sources and preparing a cited summary...")
        self.fetch_pool.start(task)

    def show_research_summary(self, result):
        summary, failures, sources = result
        dialog = QDialog(self)
        dialog.setWindowTitle("AI research summary - verify before use")
        dialog.resize(800, 600)
        layout = QVBoxLayout(dialog)
        text = QTextEdit()
        text.setReadOnly(True)
        content = [str(summary.get("summary", "")), "", "Findings:"]
        sources_by_id = {source.source_id: source for source in sources}
        for finding in summary.get("findings", []):
            cited = [
                sources_by_id[source_id]
                for source_id in finding.get("source_ids", [])
                if source_id in sources_by_id
            ]
            ids = "; ".join(
                f"{source.title} - {source.url}" for source in cited
            )
            content.append(f"- {finding.get('claim', '')} [Sources: {ids}]")
        content.extend(["", "Conflicts:"])
        content.extend(f"- {item}" for item in summary.get("conflicts", []))
        content.extend(["", "Open questions:"])
        content.extend(f"- {item}" for item in summary.get("open_questions", []))
        if failures:
            content.extend(["", "Sources not fetched:"])
            content.extend(f"- {item.get('url')}: {item.get('error')}" for item in failures)
        content.extend([
            "",
            "AI-generated draft. Verify each claim and cited source before using it.",
        ])
        text.setPlainText("\n".join(content))
        layout.addWidget(text)
        dialog.exec()

    def download_authorized_media(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        url, ok = QInputDialog.getText(
            self,
            "Direct media URL",
            "Direct public video, audio, or image file URL (not a webpage):",
        )
        if not ok or not url.strip():
            return
        asset_type, ok = QInputDialog.getItem(
            self,
            "Media type",
            "Select the expected file type:",
            ["video", "audio", "image"],
            0,
            False,
        )
        if not ok:
            return
        rights_options = [
            "I own this media",
            "Licensed for this use",
            "Verified public domain",
            "Other authorized use",
        ]
        rights_label, ok = QInputDialog.getItem(
            self,
            "Confirm media rights",
            "Confirm you are legally authorized to download and use this media:",
            rights_options,
            0,
            False,
        )
        if not ok:
            return
        rights_status = {
            rights_options[0]: "owned",
            rights_options[1]: "licensed",
            rights_options[2]: "public_domain",
            rights_options[3]: "authorized",
        }[rights_label]
        answer = QMessageBox.question(
            self,
            "Confirm download and reuse rights",
            "The app cannot verify copyright or license terms. Download only a direct public "
            "media file that you own, have licensed, verified as public domain, or are otherwise "
            "authorized to use. Public availability alone is not permission. Downloads are limited "
            "to 2 GiB and are never taken from YouTube watch pages or login-protected sources.\n\n"
            "Do you confirm the rights basis you selected is accurate?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        attribution, ok = QInputDialog.getText(
            self,
            "Attribution",
            "Required credit / attribution (if applicable):",
        )
        if not ok:
            return
        rights_notes, ok = QInputDialog.getText(
            self,
            "Rights details",
            "License or authorization details (optional):",
        )
        if not ok:
            return

        task = _MediaDownloadTask(
            str(self.project.root.resolve()),
            url.strip(),
            asset_type,
        )
        task.signals.completed.connect(
            lambda result: self.import_downloaded_media(
                result, rights_status, attribution, rights_notes
            )
        )
        task.signals.failed.connect(self.show_fetch_error)
        task.signals.completed.connect(lambda _: self._release_fetch_task(task))
        task.signals.failed.connect(lambda _: self._release_fetch_task(task))
        self.fetch_tasks.append(task)
        self.research_status.setText(
            f"Downloading authorized {asset_type} from the direct URL (maximum 2 GiB)..."
        )
        self.fetch_pool.start(task)

    def import_downloaded_media(self, completed, rights_status, attribution, rights_notes):
        project_root, url, asset_type, downloaded_path = completed
        temp_path = Path(downloaded_path)
        if self.project is None or str(self.project.root.resolve()) != project_root:
            self.research_status.setText(
                "Download finished, but the active project changed; media was not imported."
            )
            QMessageBox.warning(
                self,
                "Project changed",
                f"The downloaded file was left in:\n{temp_path}\n"
                "Import it manually after reopening the intended project.",
            )
            return
        try:
            if not any(source.get("url") == url for source in self.project.sources):
                self.project.add_source(
                    title=temp_path.name,
                    url=url,
                    source_type="direct_media",
                    notes=(
                        f"Downloaded after user-confirmed {rights_status} rights declaration. "
                        f"Rights details: {rights_notes or 'not supplied'}. "
                        "Verify the source terms and required attribution."
                    ),
                )
            asset = self.project.add_asset(
                asset_type,
                str(temp_path),
                source_url=url,
                rights_status=rights_status,
                rights_notes=rights_notes,
                attribution=attribution,
                speaker_role="evidence" if asset_type == "audio" else None,
            )
            self.project.save()
            temp_path.unlink(missing_ok=True)
            self.refresh_assets()
            self.refresh_sources()
            self.research_status.setText(
                f"Downloaded and organized {asset_type} asset {asset['id']} with "
                f"{rights_status} rights declaration."
            )
            self.log(self.research_status.text())
        except Exception as exc:
            self.show_fetch_error(f"Media was downloaded but could not be imported: {exc}")

    def export_capcut_scripts(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        if not self.project.scenes:
            QMessageBox.warning(self, "No scenes", "Run the one-prompt workflow first.")
            return
        output_dir = QFileDialog.getExistingDirectory(
            self,
            "Choose folder for CapCut narration scripts",
            str(self.project.root),
        )
        if not output_dir:
            return
        try:
            manifest = export_capcut_scripts(self.project.scenes, output_dir)
            self.research_status.setText(
                f"Exported {len(manifest)} CapCut TTS text chunk(s), each under 500 characters, "
                f"to {output_dir}."
            )
            self.log(self.research_status.text())
            QMessageBox.information(
                self,
                "CapCut scripts ready",
                f"Created {len(manifest)} numbered text chunks in:\n{output_dir}\n\n"
                "Use the voice named in each filename, and keep that full filename when exporting "
                "(for example scene_001_turn_02_anon_part_01.wav). Only Karma, Anon, or Justice "
                "may voice host dialogue. Import all clips together; the app checks speaker labels "
                "and aligns each turn in order.",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Could not export CapCut scripts", str(exc))

    def import_capcut_scene_clips(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        if not self.project.scenes:
            QMessageBox.warning(self, "No scenes", "Run the one-prompt workflow first.")
            return

        legacy_scenes = [
            scene for scene in self.project.scenes
            if not scene.get("dialogue") and str(scene.get("narration", "")).strip()
        ]
        legacy_speaker = None
        if legacy_scenes:
            legacy_speaker, ok = QInputDialog.getItem(
                self,
                "Assign legacy CapCut speaker",
                "These scenes have no speaker-tagged dialogue. Which approved voice was used?",
                ["Karma", "Anon", "Justice"],
                0,
                False,
            )
            if not ok:
                return
            legacy_speaker = legacy_speaker.lower()

        expected = {}
        for scene_index, scene in enumerate(self.project.scenes, 1):
            dialogue = scene.get("dialogue") or []
            turns = (
                [(turn_index, turn["speaker"], turn["text"])
                 for turn_index, turn in enumerate(dialogue, 1)]
                if dialogue
                else [(1, legacy_speaker or "karma", scene.get("narration", ""))]
            )
            for turn_index, speaker, text in turns:
                for part_index, _part in enumerate(split_tts_text(text), 1):
                    key = (scene_index, turn_index, part_index)
                    if dialogue:
                        stem = (
                            f"scene_{scene_index:03d}_turn_{turn_index:02d}_"
                            f"{speaker}_part_{part_index:02d}"
                        )
                    else:
                        stem = f"scene_{scene_index:03d}_part_{part_index:02d}"
                    expected[key] = {"speaker": speaker, "stem": stem}
        if not expected:
            QMessageBox.warning(self, "No dialogue", "There are no speaker-tagged voice turns to export.")
            return

        file_paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Select all speaker-matched CapCut scene audio clips",
            "",
            "Audio Files (*.wav *.mp3 *.m4a *.aac *.ogg *.flac)",
        )
        if not file_paths:
            return

        dialogue_pattern = re.compile(
            r"^scene_(\d{3,})_turn_(\d{2,})_(karma|anon|justice)_part_(\d{2,})$",
            re.IGNORECASE,
        )
        legacy_pattern = re.compile(r"^scene_(\d{3,})_part_(\d{2,})$", re.IGNORECASE)
        selected = {}
        for filename in file_paths:
            stem = Path(filename).stem
            match = dialogue_pattern.fullmatch(stem)
            if match:
                key = (
                    int(match.group(1)),
                    int(match.group(2)),
                    int(match.group(4)),
                )
                filename_speaker = match.group(3).lower()
            else:
                legacy_match = legacy_pattern.fullmatch(stem)
                if not legacy_match:
                    QMessageBox.warning(
                        self,
                        "Audio filename does not match",
                        "Expected a speaker-tagged name such as "
                        "scene_001_turn_02_anon_part_01.wav.",
                    )
                    return
                key = (int(legacy_match.group(1)), 1, int(legacy_match.group(2)))
                filename_speaker = None
            if key not in expected:
                QMessageBox.warning(
                    self,
                    "Unexpected audio clip",
                    f"No exported dialogue turn matches {Path(filename).name}.",
                )
                return
            expected_speaker = expected[key]["speaker"]
            if filename_speaker and filename_speaker != expected_speaker:
                QMessageBox.warning(
                    self,
                    "Speaker mismatch",
                    f"{Path(filename).name} is labeled {filename_speaker.title()}, but this "
                    f"script turn belongs to {expected_speaker.title()}.",
                )
                return
            if key in selected:
                QMessageBox.warning(
                    self,
                    "Duplicate audio clip",
                    f"More than one audio file matches scene {key[0]}, turn {key[1]}, "
                    f"part {key[2]}.",
                )
                return
            selected[key] = filename

        missing = sorted(set(expected) - set(selected))
        if missing:
            names = ", ".join(
                f"{expected[key]['stem']}.wav"
                for key in missing[:12]
            )
            QMessageBox.warning(
                self,
                "CapCut clips are incomplete",
                f"Select every exported scene clip. Missing: {names}",
            )
            return

        durations = {}
        try:
            for key, filename in selected.items():
                audio = AudioFileClip(filename)
                try:
                    duration = float(audio.duration)
                finally:
                    audio.close()
                if not math.isfinite(duration) or duration <= 0:
                    raise ValueError(f"{Path(filename).name} has no valid audio duration.")
                durations[key] = duration
        except Exception as exc:
            QMessageBox.critical(self, "Could not read CapCut audio", str(exc))
            return

        if self.project.timeline:
            answer = QMessageBox.question(
                self,
                "Replace narration clips",
                "Replace existing narration/voiceover timeline clips with these scene clips? "
                "Other audio, such as evidence playback or music, will be retained.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        previous_timeline = list(self.project.timeline)
        previous_scenes = [dict(scene) for scene in self.project.scenes]
        previous_assets = list(self.project.assets)
        previous_script = self.project.script
        try:
            self.project.timeline = [
                item for item in self.project.timeline
                if not (
                    item.get("role") in {"narration", "voiceover"}
                    and (self.project.get_asset_by_id(item.get("asset_id")) or {}).get("type") == "audio"
                )
            ]
            for scene_index, scene in enumerate(self.project.scenes, 1):
                voice_duration = sum(
                    duration
                    for (number, _turn, _part), duration in durations.items()
                    if number == scene_index
                )
                scene["duration"] = max(float(scene.get("duration", 0)), voice_duration)

            self.project.build_scene_timeline()
            scene_starts = {}
            cursor = 0.0
            for scene_index, scene in enumerate(self.project.scenes, 1):
                scene_starts[scene_index] = cursor
                cursor += float(scene["duration"])

            for scene_index, scene in enumerate(self.project.scenes, 1):
                clip_cursor = scene_starts[scene_index]
                scene_keys = sorted(
                    key for key in expected if key[0] == scene_index
                )
                for _scene_number, turn_index, part_index in scene_keys:
                    key = (scene_index, turn_index, part_index)
                    filename = selected[key]
                    duration = durations[key]
                    speaker = expected[key]["speaker"]
                    asset = self.project.add_asset(
                        "audio",
                        filename,
                        duration=duration,
                        rights_status="owned",
                        rights_notes="User-generated narration exported from CapCut.",
                        speaker_role=speaker,
                    )
                    self.project.timeline.append({
                        "asset_id": asset["id"],
                        "start": clip_cursor,
                        "duration": duration,
                        "role": "narration",
                        "scene_id": scene["id"],
                        "speaker_role": speaker,
                        "turn_number": turn_index,
                        "part_number": part_index,
                        "script_sha256": voice_parts(self.project).get((scene["id"], turn_index, part_index, speaker)),
                    })
                    clip_cursor += duration

            if self.project.case_info.get("jinxd_production_version") == "13.6":
                plan = build_episode_plan(
                    self.project,
                    self.project.case_info["jinxd_library_root"],
                )
                self.project.build_jinxd_timeline(plan)
            self.project.save()
        except Exception as exc:
            self.project.timeline = previous_timeline
            self.project.scenes = previous_scenes
            self.project.script = previous_script
            asset_dir = (self.project.root / "assets").resolve()
            for asset in self.project.assets[len(previous_assets):]:
                try:
                    managed_path = Path(asset.get("path", "")).resolve(strict=False)
                    managed_path.relative_to(asset_dir)
                    managed_path.unlink(missing_ok=True)
                except ValueError:
                    continue
                except OSError as cleanup_error:
                    self.log(f"Could not remove incomplete imported audio copy: {cleanup_error}")
            self.project.assets = previous_assets
            QMessageBox.critical(self, "Could not align CapCut narration", str(exc))
            return

        self.script_box.setPlainText(self.project.script)
        self.refresh_assets()
        self.refresh_scenes()
        self.refresh_timeline()
        subtitle_path = build_project_subtitles(self.project, str(self.project.root))
        self.research_status.setText(
            f"Aligned {len(selected)} CapCut voice clip(s) across {len(self.project.scenes)} scenes. "
            f"Scene timing now covers each measured voice duration; captions refreshed at {Path(subtitle_path).name}. "
            "Review sync and evidence pauses."
        )
        self.log(self.research_status.text())
        self.start_episode_preview_render()

    def _release_fetch_task(self, task):
        signals = getattr(task, "signals", None)
        if signals is not None:
            for signal in (signals.completed, signals.failed, signals.progress, signals.stage):
                try:
                    signal.disconnect()
                except (TypeError, RuntimeError):
                    pass
            signals.deleteLater()
            task.signals = None
        if task in self.fetch_tasks:
            self.fetch_tasks.remove(task)
        if not self.fetch_tasks and self._pending_auto_build_root:
            requested = self._pending_auto_build_root
            self._pending_auto_build_root = None
            if self.project and str(self.project.root.resolve()) == requested:
                QTimer.singleShot(0, self.start_automatic_build)

    def show_fetch_error(self, message):
        self.research_status.setText(f"Source fetch failed: {message}")
        QMessageBox.warning(self, "Source fetch failed", message)

    def show_episode_research_error(self, project_root, message):
        self._auto_build_root = None
        project = self.project
        is_active_project = (
            project is not None
            and str(project.root.resolve()) == str(Path(project_root).resolve())
        )
        if is_active_project:
            if project.case_info.get("research_compile_only"):
                project.case_info["research_compilation_status"] = "failed"
                project.case_info["research_compilation_error"] = message
                project.case_info.pop("research_compile_only", None)
                project.save()
            self.research_status.setText(f"Research compilation failed: {message}")
            QMessageBox.warning(self, "Research compilation failed", message)
            return

        try:
            inactive_project = Project.load(project_root)
        except (OSError, ValueError, KeyError) as exc:
            self.log(f"Research failed for inactive project {project_root}; could not update its status: {exc}")
            return
        if inactive_project.case_info.get("research_compile_only"):
            inactive_project.case_info["research_compilation_status"] = "failed"
            inactive_project.case_info["research_compilation_error"] = message
            inactive_project.case_info.pop("research_compile_only", None)
            inactive_project.save()
        self.log(f"Research failed for inactive project {project_root}: {message}")

    def show_fetched_source(self, source):
        self.research_status.setText(
            f"Fetched {source.title}; extracted {len(source.content)} text characters "
            f"and {len(source.tables)} table(s). Cached locally."
        )
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Source preview - {source.title}")
        dialog.resize(850, 600)
        layout = QVBoxLayout(dialog)
        text = QTextEdit()
        text.setReadOnly(True)
        content = (
            f"Title: {source.title}\n"
            f"URL: {source.url}\n"
            f"Type: {source.metadata.get('content_type', source.source_type)}\n"
            f"Fetched: {source.fetched_at}\n\n"
            f"{source.content[:30000]}"
        )
        if source.tables:
            content += "\n\nExtracted tables:\n" + json.dumps(
                source.tables,
                ensure_ascii=False,
                indent=2,
            )[:15000]
        text.setPlainText(content)
        layout.addWidget(text)
        dialog.exec()

    def add_manual_source(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        try:
            self.project.add_source(
                title=self.source_title_input.text(),
                url=self.source_url_input.text(),
                publisher=self.source_publisher_input.text(),
                notes=self.source_notes_input.text(),
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid source", str(exc))
            return
        self.project.save()
        self.source_title_input.clear()
        self.source_url_input.clear()
        self.source_publisher_input.clear()
        self.source_notes_input.clear()
        self.refresh_sources()

    def verify_selected_sources(self):
        if self.project is None:
            return
        selected_ids = {
            item.data(Qt.ItemDataRole.UserRole)
            for item in self.sources_list.selectedItems()
        }
        if not selected_ids:
            QMessageBox.warning(self, "No sources selected", "Select source records to verify.")
            return
        for source in self.project.sources:
            if source["id"] in selected_ids:
                source["verified"] = True
        self.project.save()
        self.refresh_sources()

    def refresh_sources(self):
        if not hasattr(self, "sources_list"):
            return
        self.sources_list.clear()
        if self.project is None:
            return
        for source in self.project.sources:
            claim_status = (
                "claims fact-checked" if source.get("verified") else "claims need fact-check"
            )
            link_status = source.get("link_check_status", "unchecked")
            item = QListWidgetItem(
                f"[{claim_status} | link: {link_status}] {source.get('title', '')} - "
                f"{source.get('publisher', '')}\n{source.get('url', '')}"
            )
            item.setToolTip(source.get("link_check_note", ""))
            item.setData(Qt.ItemDataRole.UserRole, source["id"])
            self.sources_list.addItem(item)

    def add_scene(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        source_ids = [
            item.data(Qt.ItemDataRole.UserRole)
            for item in self.sources_list.selectedItems()
        ]
        asset_id = self.selected_asset_id
        if asset_id and self.project.get_asset_by_id(asset_id) is None:
            asset_id = None
        try:
            dialogue_text = self.scene_dialogue_input.toPlainText().strip()
            narration_text = self.scene_narration_input.toPlainText().strip()
            if dialogue_text and narration_text:
                raise ValueError(
                    "Use the dialogue turns field or single-speaker text, not both."
                )
            if dialogue_text:
                dialogue = parse_dialogue_text(dialogue_text)
            elif narration_text:
                dialogue = [{
                    "speaker": self.scene_speaker_selector.currentData(),
                    "text": narration_text,
                }]
            else:
                dialogue = None
            self.project.add_scene(
                title=self.scene_title_input.text(),
                duration=self.scene_duration_input.value(),
                narration=narration_text,
                cue=self.scene_cue_input.text(),
                asset_id=asset_id,
                source_ids=source_ids,
                notes=self.scene_notes_input.text(),
                gap_mode=self.scene_gap_mode_check.isChecked(),
                dialogue=dialogue,
                section_type=self.scene_section_selector.currentData(),
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Could not add scene", str(exc))
            return
        self.project.save()
        self.script_box.setPlainText(self.project.script)
        self.scene_title_input.clear()
        self.scene_narration_input.clear()
        self.scene_dialogue_input.clear()
        self.scene_cue_input.clear()
        self.scene_notes_input.clear()
        self.scene_gap_mode_check.setChecked(False)
        self.refresh_scenes()

    def refresh_scenes(self):
        if not hasattr(self, "scenes_table"):
            return
        self.scenes_table.setRowCount(0)
        if self.project is None:
            return
        start = 0.0
        for scene in self.project.scenes:
            row = self.scenes_table.rowCount()
            self.scenes_table.insertRow(row)
            asset = self.project.get_asset_by_id(scene.get("asset_id")) if scene.get("asset_id") else None
            values = [
                scene.get("title", ""),
                f"{start:.1f}",
                f"{float(scene.get('duration', 0)):.1f}",
                scene.get("section_type", "case_breakdown"),
                Path(asset["path"]).name if asset else "",
                scene.get("cue", ""),
                scene_script_text(scene),
            ]
            for column, value in enumerate(values):
                self.scenes_table.setItem(row, column, QTableWidgetItem(str(value)))
            start += float(scene.get("duration", 0) or 0)

    def remove_scene(self):
        if self.project is None:
            return
        row = self.scenes_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No scene selected", "Select a scene first.")
            return
        self.project.remove_scene(row)
        self.project.save()
        self.script_box.setPlainText(self.project.script)
        self.refresh_scenes()

    def start_keyword_radar(self):
        if any(isinstance(t, (_RadarTask, _EpisodeResearchTask, _AutoBuildTask)) for t in self.fetch_tasks):
            QMessageBox.information(self, "Research active", "A discovery or research job is already running.")
            return
        raw = self.quick_prompt_input.text().strip()
        preferred, ok = QInputDialog.getText(self, "Keyword radar", "Optional preferred case or topic. Google-style OR, -exclusions, site:, after:, before: and quoted phrases are supported. Leave blank to use your search keywords:")
        if not ok:
            return
        keywords = [p.strip() for p in raw.split(",") if p.strip()] or list(DEFAULT_KEYWORDS)
        # A single search in the top bar is a topic in its own right.
        chosen = preferred.strip() or (keywords[0] if len(keywords) == 1 else "")
        try:
            from google_query import SearchQuery
            for query in [*keywords, chosen]:
                SearchQuery(query)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid search", str(exc))
            return
        task = _RadarTask(keywords[:6], chosen)
        task.signals.completed.connect(self.show_keyword_radar)
        task.signals.failed.connect(self.show_fetch_error)
        task.signals.completed.connect(lambda _: self._release_fetch_task(task))
        task.signals.failed.connect(lambda _: self._release_fetch_task(task))
        self.fetch_tasks.append(task)
        self.research_status.setText("Searching public records, official releases, auditor footage, archives and news.")
        self.fetch_pool.start(task)

    def show_keyword_radar(self, result):
        candidates, path = result
        if not candidates:
            QMessageBox.warning(self, "No supported candidates", "No usable distinct story groups. Review fetch failures in " + path)
            return
        labels = [f"{i+1}. {'[Preferred] ' if c.get('preferred_match') else ''}{c['title']} ({c['source_count']} sources, {c['distinct_hosts']} hosts)" for i,c in enumerate(candidates)]
        plan = json.loads(Path(path).read_text(encoding="utf-8"))
        preferred_error = plan.get("provider_errors", {}).get("preferred_case")
        if preferred_error:
            QMessageBox.information(self, "Preferred case not found", preferred_error + "\nChoose an alternative only if you want to cover it.")
        choice, ok = QInputDialog.getItem(self, "Ranked story slate", "Separate candidate projects saved. Choose a case to draft now; remaining cases stay queued.", labels, 0, False)
        if not ok:
            return
        candidate = candidates[labels.index(choice)]
        self.project = Project.load(candidate["project_path"])
        self.selected_asset_id = None
        self.project_name_input.setText(self.project.name)
        self.script_box.setPlainText(self.project.script)
        self.refresh_assets()
        self.refresh_timeline()
        self.refresh_sources()
        self.refresh_scenes()
        self.load_case_fields()
        self.archive_query_input.setText(candidate["title"])
        instruction = "Investigate only this specific case: " + candidate["title"] + ". Use only the supplied case records. Important urgent stories may be concise; never pad or invent facts."
        if candidate.get("incident_relationship_review_required"):
            instruction += " The source list is a research dossier, not proof of one incident. First distinguish dates, jurisdictions and events. Include only material demonstrably related to the same incident; omit unrelated incidents and flag uncertain links for review. Do not merge separate charges or claim corroboration based only on a shared name."
        self.ai_instruction_input.setText(instruction)
        self.quick_prompt_input.setText(instruction)
        self.ai_provider_selector.setCurrentIndex(self.ai_provider_selector.findData("ollama"))
        self.tabs.setCurrentIndex(1)
        self.research_and_build_episode(auto_build=True)

    def start_fast_build(self):
        if self.fetch_tasks:
            QMessageBox.information(self, "Job active", "Finish the current job before building.")
            return
        suggested = self.quick_prompt_input.text().strip()
        if not suggested and self.project is not None:
            suggested = self.project.case_info.get("case_name", "")
        case, ok = QInputDialog.getText(self, "Fast Build", "Exact case name (one incident, not a broad topic):", text=suggested)
        case = case.strip()
        if not ok or not case:
            return
        # Reuse only the exact active case. A new case gets its own folder;
        # existing scripts, edits and source files are never replaced.
        active = self.project.case_info.get("case_name", "") if self.project else ""
        if self.project is None or active.casefold().strip() != case.casefold():
            name = "fast_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            self.project = Project(name, str(Path("projects").resolve() / name), target_duration=600)
            self.project.case_info.update(case_name=case, episode_name=case)
            self.project_name_input.setText(name)
            self.script_box.clear()
            self.refresh_assets()
            self.refresh_timeline()
            self.refresh_sources()
            self.refresh_scenes()
            self.load_case_fields()
        self.project.case_info.update(production_mode="fast", automatic_build_requested=True,
            publication_hold=True, managed_newsroom=True)
        self.project.save()
        self.quick_prompt_input.setText(case)
        self.ai_instruction_input.setText(case)
        self.archive_query_input.setText(case)
        self._launch_automatic_build()

    def start_automatic_build(self):
        if self.fetch_tasks:
            QMessageBox.information(self, "Job active", "Finish the current job before building.")
            return
        if self.project is not None:
            self.project.case_info["production_mode"] = "deep"
        if self.project is None or not self.project.scenes:
            prompt = self.quick_prompt_input.text().strip() or self.ai_instruction_input.text().strip()
            if not prompt:
                prompt, ok = QInputDialog.getText(self, "Choose your episode", "Enter the exact case or story you want to investigate:")
                if not ok or not prompt.strip():
                    return
            self.quick_prompt_input.setText(prompt)
            self.ai_instruction_input.setText(prompt)
            self.archive_query_input.setText(prompt)
            self.ai_provider_selector.setCurrentIndex(self.ai_provider_selector.findData("ollama"))
            self.research_and_build_episode(auto_build=True)
            return
        self.project.save()
        self._launch_automatic_build()

    def _launch_automatic_build(self):
        task = _AutoBuildTask(str(self.project.root.resolve()))
        task.signals.stage.connect(self.research_status.setText)
        task.signals.stage.connect(self.log)
        task.signals.completed.connect(self.finish_automatic_build)
        task.signals.failed.connect(self.fail_automatic_build)
        task.signals.completed.connect(lambda _: self._release_fetch_task(task))
        task.signals.failed.connect(lambda _: self._release_fetch_task(task))
        self.fetch_tasks.append(task)
        self.tabs.setEnabled(False)
        mode = self.project.case_info.get("production_mode", "deep")
        self.research_status.setText("Fast Build: footage-first private review." if mode == "fast" else "Deep investigation: finding original V13.6 runtime and discovering case footage.")
        self.fetch_pool.start(task)

    def finish_automatic_build(self, result):
        self.tabs.setEnabled(True)
        root, report = result
        if self.project is not None and str(self.project.root.resolve()) == root:
            self.project = Project.load(root)
            self.refresh_assets()
            self.refresh_timeline()
            self.refresh_scenes()
            self.refresh_sources()
        message = (f"Private production pass: {report['status']}\n"
                   f"Acquired footage: {len(report.get('media', []))} source(s)\n"
                   f"Measured voice parts: {len(report.get('voices', []))}\n"
                   f"Report: {report.get('report_path','')}\n")
        if report.get("omitted_scene_ids"):
            message += f"PARTIAL REVIEW ONLY: {len(report['omitted_scene_ids'])} incomplete scene(s) omitted. Original script retained.\n"
        errors = report.get("errors", [])
        if errors:
            message += "\nOutstanding issues:\n" + "\n".join(str(e)[:300] for e in errors[:8])
        if report.get("render_validation"):
            message += "\nAutomatic media validation: " + report["render_validation"]["status"]
        if report.get("output"):
            message += "\nPrivate review: " + report["output"]
            self.media_player.setSource(QUrl.fromLocalFile(report["output"]))
            self.tabs.setCurrentWidget(self.editor_page)
            self.media_player.play()
        self.research_status.setText(message)
        self.log(message)
        QMessageBox.information(self, "Production pass finished", message)

    def fail_automatic_build(self, message):
        self.tabs.setEnabled(True)
        self.research_status.setText("Build stopped: " + message)
        self.log(message)
        QMessageBox.warning(self, "Automatic build stopped", message)

    def fill_storyboard(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Open a case project first.")
            return
        if self.fetch_tasks:
            QMessageBox.warning(self, "Job active", "Wait for active jobs before filling storyboard.")
            return
        report = write_report(self.project)
        filename, _ = QFileDialog.getOpenFileName(self, "Open reviewed asset manifest (optional)", str(self.project.root), "JSON (*.json)")
        if not filename:
            detail = "\n".join(report["preview_blockers"]) or "Assets aligned; review accuracy, captions and timing."
            QMessageBox.information(self, "Storyboard worklist", detail + "\n\n" + str(self.project.root / "production_fulfillment.json"))
            return
        task = _FulfillmentTask(str(self.project.root), filename)
        task.signals.completed.connect(self.finish_fulfillment)
        task.signals.failed.connect(self.fail_fulfillment)
        task.signals.completed.connect(lambda _: self._release_fetch_task(task))
        task.signals.failed.connect(lambda _: self._release_fetch_task(task))
        self.fetch_tasks.append(task)
        self.research_status.setText("Linking approved assets and measuring narration; authorized direct downloads may be retrieved.")
        self.setEnabled(False)
        self.fetch_pool.start(task)

    def finish_fulfillment(self, result):
        self.setEnabled(True)
        project_root, report = result
        self.project = Project.load(project_root)
        self.refresh_assets()
        self.refresh_scenes()
        self.refresh_timeline()
        detail = "\n".join(report["preview_blockers"]) or "Assets aligned; review accuracy, captions and timing."
        self.research_status.setText(detail)
        self.log(detail)
        QMessageBox.information(self, "Storyboard fulfillment", detail)
        if not report["preview_blockers"]:
            self.start_episode_preview_render()

    def fail_fulfillment(self, message):
        self.setEnabled(True)
        QMessageBox.critical(self, "Fulfillment failed", message)

    def approve_urgent_report(self):
        if self.fetch_tasks:
            QMessageBox.information(self, "Production active", "Finish the current job before modifying the runtime decision.")
            return
        if self.project is None:
            QMessageBox.warning(self, "No project", "Open the specific urgent case first.")
            return
        reason, ok = QInputDialog.getText(self, "Approve urgent short report", "Why is this case important enough for a concise report? Blank restores normal runtime.")
        if not ok:
            return
        self.project.case_info["urgent_short_report_approved"] = bool(reason.strip())
        self.project.case_info["urgent_short_report_reason"] = reason.strip()
        self.project.save()
        write_report(self.project)
        self.log("Updated case-specific runtime exception. Other checks remain.")

    def _run_from_quick_bar(self):
        text = self.quick_prompt_input.text().strip()
        if text:
            self.ai_instruction_input.setText(text)
        self.tabs.setCurrentIndex(1)
        self.research_and_build_episode()

    def research_and_build_episode(self, auto_build=False):
        if any(isinstance(t, (_EpisodeResearchTask, _AutoBuildTask)) for t in self.fetch_tasks):
            QMessageBox.information(self, "Research active", "Wait for the current case research to finish before starting another.")
            return
        instruction = self.ai_instruction_input.text().strip() or self.quick_prompt_input.text().strip()
        if instruction and not self.ai_instruction_input.text().strip():
            self.ai_instruction_input.setText(instruction)
        if not instruction:
            QMessageBox.warning(self, "No prompt", "Type the case and episode request into the AI prompt.")
            return

        if self.project is None:
            projects_root = Path("projects").resolve()
            projects_root.mkdir(parents=True, exist_ok=True)
            project_name = f"episode_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            project_root = projects_root / project_name
            self.project = Project(project_name, str(project_root))
            self.project.save()
            self.project_name_input.setText(project_name)
            self.refresh_assets()
            self.refresh_timeline()
            self.refresh_sources()
            self.refresh_scenes()
            self.load_case_fields()
            self.log(f"Created project automatically from AI prompt: {project_root}")

        if auto_build and not self.case_name_input.text().strip():
            name = self.archive_query_input.text().strip() or instruction
            self.case_name_input.setText(name[:180])
            if not self.episode_name_input.text().strip():
                self.episode_name_input.setText(name[:180])
        self.save_case_details()
        self.project.case_info["automatic_build_requested"] = bool(auto_build)
        self.project.case_info["research_prompt"] = instruction
        self.project.save()
        project_context = {
            "name": self.project.name,
            "case_info": dict(self.project.case_info),
            "target_duration": self.project.target_duration,
            "sources": [dict(source) for source in self.project.sources],
            "assets": [dict(asset) for asset in self.project.assets],
        }
        if self.project.scenes or self.project.timeline:
            answer = QMessageBox.question(
                self,
                "Replace current draft and edit?",
                "The one-prompt workflow will replace existing scenes and visual timeline "
                "items with a new researched draft. Project sources and assets remain, but old narration "
                "will be detached to prevent script mismatches. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self._auto_build_root = str(self.project.root.resolve()) if auto_build else None
        task = _EpisodeResearchTask(
            project_root=str(self.project.root.resolve()),
            query=(
                self.archive_query_input.text().strip()
                or instruction
            ),
            instruction=instruction,
            project_context=project_context,
            cache_path=str(Path(self.project.root) / "research_cache.sqlite3"),
            provider=self.ai_provider_selector.currentData(),
        )
        task.signals.completed.connect(self.show_episode_research_draft)
        task.signals.stage.connect(self.research_status.setText)
        task.signals.stage.connect(self.log)
        task.signals.failed.connect(
            lambda message, root=str(self.project.root.resolve()):
            self.show_episode_research_error(root, message)
        )
        task.signals.completed.connect(lambda _: self._release_fetch_task(task))
        task.signals.failed.connect(lambda _: self._release_fetch_task(task))
        self.fetch_tasks.append(task)
        if self.project.case_info.get("research_compile_only"):
            self.research_status.setText(
                "Researching public sources and compiling an unverified source ledger, timed outline, "
                "and blueprint. No media download, preview render, or publication will be started."
            )
        else:
            self.research_status.setText(
                "Researching case records and drafting scenes locally. A preview is generated only if the storyboard is fulfilled."
            )
        self.fetch_pool.start(task)

    def recover_research(self):
        if any(isinstance(t, (_EpisodeResearchTask, _AutoBuildTask)) for t in self.fetch_tasks):
            QMessageBox.information(self, "Research active", "A research job is still running.")
            return
        if self.project is None:
            self.open_project()
        if self.project is None:
            return
        root = self.project.root.resolve()
        folder = root / "research_results"
        if not folder.is_dir():
            QMessageBox.information(self, "No saved results", "This project has no recoverable result yet. Run Quick draft with this case open.")
            return
        filename, _ = QFileDialog.getOpenFileName(self, "Recover research for this project", str(folder), "JSON (*.json)")
        if not filename:
            return
        if self.project.scenes or self.project.timeline:
            answer = QMessageBox.question(self, "Apply saved draft?", "This replaces the current scene draft and visual timeline. Original media and saved research remain.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return
        try:
            result = load_result(filename, root)
            self.show_episode_research_draft((str(root), result, filename))
        except Exception as exc:
            QMessageBox.warning(self, "Recovery failed", str(exc))

    def show_episode_research_draft(self, completed):
        project_root, result, saved = completed
        self.log("Research result saved: " + saved)
        if self.project is None or str(self.project.root.resolve()) != project_root:
            try:
                inactive_project = Project.load(project_root)
            except (OSError, ValueError, KeyError) as exc:
                self.log(
                    f"Research finished for inactive project {project_root}; "
                    f"could not update its status: {exc}"
                )
            else:
                if inactive_project.case_info.pop("research_compile_only", None):
                    inactive_project.case_info["research_compilation_status"] = "saved_for_recovery"
                    inactive_project.case_info["research_compilation_error"] = (
                        "The active project changed; the completed result is saved at " + saved
                    )
                    inactive_project.save()
            self.research_status.setText(
                "Research saved in its original project. Open that project and click Recover research."
            )
            QMessageBox.information(
                self,
                "Project changed",
                "Your completed research was preserved in its original project. Open that project and click Recover research.\n\n" + saved,
            )
            return

        source_ids_by_url = {
            source["url"]: source["id"] for source in self.project.sources
        }
        self.project.scenes = []
        self.project.timeline = [
            item
            for item in self.project.timeline
            if (self.project.get_asset_by_id(item.get("asset_id")) or {}).get("type") == "audio"
            and item.get("role") not in {"narration", "voiceover"}
        ]
        self.project.production_audio_timeline = []
        self.project.case_info["managed_newsroom"] = True
        self.project.case_info.pop("urgent_short_report_approved", None)
        self.project.case_info.pop("urgent_short_report_reason", None)
        self.project.case_info.pop("jinxd_production_version", None)
        added_sources = 0
        for source in result.report.sources:
            if source.url in source_ids_by_url:
                existing = next(s for s in self.project.sources if s["url"] == source.url)
                if source.title and (existing.get("title") == source.url or not existing.get("title")):
                    existing["title"] = source.title
                if source.publisher:
                    existing["publisher"] = source.publisher
                if source.metadata.get("media_candidates"):
                    existing["media_candidates"] = source.metadata["media_candidates"]
                continue
            try:
                project_source = self.project.add_source(
                    title=source.title,
                    url=source.url,
                    publisher=source.publisher,
                    source_type=source.source_type,
                    notes=(
                        "Retrieved source text for an AI episode draft. Verify claims and "
                        "citations manually. No media downloaded; reuse rights remain unverified."
                    ),
                )
            except ValueError as exc:
                self.log(f"Skipped invalid research source {source.url}: {exc}")
                continue
            project_source["media_candidates"] = source.metadata.get("media_candidates", [])
            source_ids_by_url[source.url] = project_source["id"]
            added_sources += 1

        added_scenes = 0
        for draft_index, draft in enumerate(result.scenes):
            try:
                duration = float(draft.get("duration", 0))
                if not math.isfinite(duration) or duration <= 0:
                    raise ValueError("Scene duration must be a positive finite number.")
                dialogue = _dialogue_for_draft(draft)
                source_urls = draft.get("source_urls", [])
                if not isinstance(source_urls, list):
                    source_urls = []
                source_ids = []
                missing_sources = []
                for url in source_urls:
                    normalized_url = str(url).strip()
                    source_id = source_ids_by_url.get(normalized_url)
                    if source_id:
                        source_ids.append(source_id)
                    else:
                        missing_sources.append(normalized_url)
                notes = str(draft.get("notes", ""))
                if not source_ids:
                    notes = f"{notes} No supplied source citation; verify before use.".strip()
                if missing_sources:
                    notes = (
                        f"{notes} AI links not in the project source ledger were omitted: "
                        f"{', '.join(missing_sources)}."
                    ).strip()
                approved_asset_ids = {
                    asset.get("id")
                    for asset in self.project.assets
                    if asset.get("type") in {"video", "image"}
                    and asset.get("rights_status") in {
                        "owned", "licensed", "public_domain", "authorized",
                    }
                    and not asset.get("local_copy_deleted")
                    and Path(asset.get("path", "")).is_file()
                }
                asset_id = (
                    str(draft.get("asset_id"))
                    if draft.get("asset_id") in approved_asset_ids
                    else None
                )
                self.project.add_scene(
                    title=str(draft.get("title", "")),
                    duration=duration,
                    dialogue=dialogue,
                    cue=str(draft.get("cue", "")),
                    asset_id=asset_id,
                    source_start=float(draft.get("source_start") or 0.0) if asset_id else 0.0,
                    source_ids=source_ids,
                    notes=f"AI draft - verify claims and sources. {notes}".strip(),
                    section_type=str(
                        draft.get("section_type")
                        or ("host_exchange" if draft_index % 2 == 0 else "case_breakdown")
                    ),
                )
                added_scenes += 1
            except (TypeError, ValueError) as exc:
                self.log(f"Skipped invalid AI scene: {exc}")

        self.project.save()
        self.script_box.setPlainText(self.project.script)
        self.refresh_sources()
        self.refresh_scenes()
        missing_scenes = []
        subtitle_path = ""
        if added_scenes:
            missing_scenes = self.project.build_scene_timeline()
            self.project.save()
            self.refresh_timeline()
            try:
                subtitle_path = build_project_subtitles(
                    self.project,
                    str(self.project.root),
                )
            except Exception as exc:
                self.log(f"Subtitle draft generation failed: {exc}")

        blueprint_path = ""
        capcut_dir = ""
        if added_scenes:
            try:
                blueprint_path = export_blueprint(self.project)
            except Exception as exc:
                self.log(f"Blueprint export failed after research: {exc}")
            try:
                capcut_dir = str(Path(self.project.root) / "capcut_scripts")
                export_capcut_scripts(self.project.scenes, capcut_dir)
            except Exception as exc:
                self.log(f"CapCut chunk export failed: {exc}")

        compile_only = bool(self.project.case_info.get("research_compile_only"))
        if compile_only:
            self.project.case_info["research_compilation_status"] = (
                "compiled_unverified" if added_scenes and blueprint_path else "partial"
            )
            self.project.case_info["research_compilation_error"] = (
                "" if added_scenes and blueprint_path
                else "A draft or blueprint could not be fully produced; review the application log."
            )
            self.project.case_info.pop("research_compile_only", None)
            self.project.save()

        warnings = "; ".join(
            f"{provider}: {message}"
            for provider, message in result.report.provider_errors.items()
        )
        duration_minutes = sum(
            float(scene.get("duration", 0) or 0)
            for scene in self.project.scenes
        ) / 60
        status = (
            f"Research draft ready: {added_sources} new source(s), "
            f"{added_scenes} scene(s), {duration_minutes:.1f} planned minutes; "
            f"{len(missing_scenes)} scene(s) use labeled placeholder cards."
        )
        if blueprint_path:
            status += f" Blueprint: {Path(blueprint_path).name}."
        if subtitle_path:
            status += f" Captions: {Path(subtitle_path).name}."
        if warnings:
            status += f" Search/fetch warnings: {warnings}"
        if compile_only:
            status += " Claims and rights remain unverified; no media was downloaded or preview rendered."
        self.research_status.setText(status)
        self.log(status)
        if added_scenes:
            self.workflow_stack.setCurrentIndex(4)
            report = write_report(self.project)
            if not compile_only and self._auto_build_root == project_root:
                self._auto_build_root = None
                self._pending_auto_build_root = project_root
                self.research_status.setText("Draft saved. Continuing automatically into footage acquisition and local voice generation.")
            elif not compile_only and not report["preview_blockers"]:
                self.start_episode_preview_render()
            elif not compile_only:
                detail = "\n".join(report["preview_blockers"])
                self.research_status.setText("DRAFT INCOMPLETE · " + status + " | Storyboard awaiting assets: " + detail)
                self.log(detail)
                QMessageBox.information(self, "Storyboard saved — not a completed video",
                    detail + "\n\nUse Build episode to automatically search for and acquire media. Fill storyboard remains an optional manual import. Worklist saved in production_fulfillment.json.")

    def start_episode_preview_render(self):
        if self.project is None:
            return
        if self.project.case_info.get("managed_newsroom"):
            report = write_report(self.project)
            if report["preview_blockers"]:
                self.log("Preview withheld: " + "; ".join(report["preview_blockers"]))
                self.research_status.setText("Storyboard incomplete: " + "; ".join(report["preview_blockers"]))
                return
        project_root = str(self.project.root.resolve())
        output_path = str(
            Path(project_root) / "output" / "episode_preview_960x540.mp4"
        )
        task = _RenderPreviewTask(project_root, output_path)
        task.signals.completed.connect(self.show_episode_preview_rendered)
        task.signals.failed.connect(self.show_fetch_error)
        task.signals.completed.connect(lambda _: self._release_fetch_task(task))
        task.signals.failed.connect(lambda _: self._release_fetch_task(task))
        self.fetch_tasks.append(task)
        self.research_status.setText(
            f"{self.research_status.text()} Rendering a 960x540 review preview in the background..."
        )
        self.fetch_pool.start(task)

    def show_episode_preview_rendered(self, completed):
        project_root, output_path = completed
        if self.project is None or str(self.project.root.resolve()) != project_root:
            return
        message = f"Review preview rendered: {output_path}"
        self.research_status.setText(message)
        self.log(message)
        QMessageBox.information(self, "Episode preview ready", f"Saved to:\n{output_path}")

    def add_scenes_to_timeline(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        cursor = 0.0
        added = 0
        for scene in self.project.scenes:
            duration = float(scene.get("duration", 0) or 0)
            asset_id = scene.get("asset_id")
            asset = self.project.get_asset_by_id(asset_id) if asset_id else None
            if asset and not asset.get("local_copy_deleted"):
                exists = any(
                    item.get("asset_id") == asset_id
                    and abs(float(item.get("start", 0)) - cursor) < 0.001
                    and abs(float(item.get("duration", 0)) - duration) < 0.001
                    for item in self.project.timeline
                )
                if not exists:
                    if asset["type"] == "audio":
                        role = {
                            "karma": "narration",
                            "anon": "narration",
                            "justice": "narration",
                            "evidence": "evidence_audio",
                            "music": "music",
                        }.get(asset.get("speaker_role"), "audio_unclassified")
                        if role == "audio_unclassified":
                            self.log(
                                f"Skipped unclassified audio asset {asset['id']} on timeline."
                            )
                            cursor += duration
                            continue
                    else:
                        role = "video"
                    self.project.add_timeline_item(asset_id, cursor, duration, role=role)
                    added += 1
            cursor += duration
        self.project.save()
        self.refresh_timeline()
        self.log(
            f"Added {added} scene asset(s) to the timeline. "
            "Narration audio still needs to be imported/placed and reviewed."
        )

    def draft_scenes_with_ai(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        instruction = self.ai_instruction_input.text().strip()
        if not instruction:
            QMessageBox.warning(self, "No instruction", "Enter an AI drafting instruction.")
            return
        self.save_case_details()
        try:
            drafts = create_ai_client(
                self.ai_provider_selector.currentData()
            ).draft_episode(self.project, instruction)
            sources_by_url = {source["url"]: source["id"] for source in self.project.sources}
            added = 0
            for draft_index, draft in enumerate(drafts):
                try:
                    duration = float(draft.get("duration", 0))
                    source_urls = draft.get("source_urls", [])
                    if not isinstance(source_urls, list):
                        source_urls = []
                    source_ids = []
                    missing_sources = []
                    for url in source_urls:
                        if url in sources_by_url:
                            source_ids.append(sources_by_url[url])
                        else:
                            missing_sources.append(str(url))
                    notes = str(draft.get("notes", ""))
                    if not source_ids:
                        notes = f"{notes} No supplied source citation; verify before use.".strip()
                    if missing_sources:
                        notes = (
                            f"{notes} AI cited links not in source ledger were omitted: "
                            f"{', '.join(missing_sources)}."
                        ).strip()
                    self.project.add_scene(
                        title=str(draft.get("title", "")),
                        duration=duration,
                        dialogue=_dialogue_for_draft(draft),
                        cue=str(draft.get("cue", "")),
                        source_ids=source_ids,
                        notes=f"AI draft - verify claims and sources. {notes}".strip(),
                        section_type=str(
                            draft.get("section_type")
                            or ("host_exchange" if draft_index % 2 == 0 else "case_breakdown")
                        ),
                    )
                    added += 1
                except (TypeError, ValueError) as exc:
                    self.log(f"Skipped invalid AI scene: {exc}")
            self.project.save()
            self.script_box.setPlainText(self.project.script)
            self.refresh_scenes()
            self.research_status.setText(
                f"Added {added} AI-drafted scene(s). Review factual claims and source links."
            )
        except (ResearchServiceError, ValueError) as exc:
            self.research_status.setText(str(exc))
            QMessageBox.warning(self, "AI drafting unavailable", str(exc))

    def export_episode_blueprint(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        self.save_case_details()
        try:
            path = export_blueprint(self.project)
        except Exception as exc:
            self.log(f"Blueprint export failed: {exc}")
            QMessageBox.critical(self, "Blueprint export failed", str(exc))
            return
        self.log(f"Exported blueprint: {path}")
        QMessageBox.information(self, "Blueprint exported", f"Saved to:\n{path}")

    def finalize_and_cleanup(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return
        if self.project.case_info.get("drive_archive_status") != "verified":
            QMessageBox.warning(
                self,
                "Drive archive not verified",
                "Render the episode to start the Drive archive. Working copies are retained "
                "until every archive file passes verification.",
            )
            return
        remaining = [
            asset for asset in self.project.assets
            if asset.get("managed_copy") and not asset.get("local_copy_deleted")
        ]
        if remaining:
            QMessageBox.warning(
                self,
                "Assets changed after archive",
                "The project changed after its last verified archive. Render again to archive "
                "the latest assets if needed. Working copies are intentionally retained "
                "until all required episode deliverables and publication destinations are verified.",
            )
            return
        QMessageBox.information(
            self,
            "Archive verified",
            "Google Drive verified the archived files. Archive verification is not "
            "publication confirmation. Automatic cleanup is disabled pending delivery verification.",
        )

    def create_project(self):
        if any(isinstance(t, (_EpisodeResearchTask, _AutoBuildTask)) for t in self.fetch_tasks):
            QMessageBox.information(self, "Research active", "Keep this project open until research completes.")
            return
        name = self.project_name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing project name", "Please fill in a project name.")
            return

        projects_root = Path("projects").resolve()
        base_path = (projects_root / name).resolve()
        try:
            base_path.relative_to(projects_root)
        except ValueError:
            QMessageBox.warning(self, "Invalid project name", "Project folders must stay inside projects/.")
            return
        if base_path == projects_root:
            QMessageBox.warning(self, "Invalid project name", "Enter a project folder name.")
            return
        if (base_path / "project.json").exists():
            QMessageBox.warning(
                self,
                "Project already exists",
                "Open the existing project instead of replacing its data.",
            )
            return

        base_dir = str(base_path)
        self.project = Project(name=name, base_dir=base_dir)
        self.selected_asset_id = None
        self.project.save()
        self.log(f"Created project: {base_dir}")
        self.refresh_assets()
        self.refresh_timeline()
        self.refresh_sources()
        self.refresh_scenes()
        self.load_case_fields()

    def open_project(self):
        if any(isinstance(t, (_EpisodeResearchTask, _AutoBuildTask)) for t in self.fetch_tasks):
            QMessageBox.information(self, "Research active", "Keep this project open until research completes.")
            return
        project_dir = QFileDialog.getExistingDirectory(self, "Open project", "projects")
        if not project_dir:
            return
        self.open_project_path(project_dir)

    def open_project_path(self, project_dir):
        try:
            self.project = Project.load(str(project_dir))
        except (OSError, ValueError, KeyError) as exc:
            QMessageBox.critical(self, "Could not open project", str(exc))
            return

        self.selected_asset_id = None
        self.project_name_input.setText(self.project.name)
        self.script_box.setPlainText(self.project.script)
        self.refresh_assets()
        self.refresh_timeline()
        self.refresh_sources()
        self.refresh_scenes()
        self.load_case_fields()
        self.log(f"Opened project: {project_dir}")
        if self.project.case_info.get("radar_candidate"):
            title = self.project.case_info.get("case_name", self.project.name)
            prompt = self.project.case_info.get("research_prompt") or ("Investigate only " + title +
                ". Use the retrieved case records, distinguish separate incidents, do not invent facts or pad runtime.")
            self.archive_query_input.setText(title)
            self.ai_instruction_input.setText(prompt)
            self.quick_prompt_input.setText(prompt)
            self.ai_provider_selector.setCurrentIndex(self.ai_provider_selector.findData("ollama"))
        self.research_status.setText("Opened " + str(self.project.case_info.get("episode_name", self.project.name)) + " · Ready for review or Quick draft.")

    def add_asset(self, asset_type: str, file_path: str | None = None):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create a project first.")
            return

        if file_path is None:
            file_path, _ = QFileDialog.getOpenFileName(
                self, f"Select {asset_type}", "", "All Files (*)"
            )
            if not file_path:
                return

        speaker_role = None
        if asset_type == "audio":
            audio_roles = [
                ("Karma narration", "karma"),
                ("Anon narration", "anon"),
                ("Justice narration", "justice"),
                ("Raw case/evidence audio (not host narration)", "evidence"),
                ("Music / ambience", "music"),
            ]
            role_label, ok = QInputDialog.getItem(
                self,
                "Identify audio role",
                "Only Karma, Anon, and Justice can be host narrators:",
                [label for label, _ in audio_roles],
                0,
                False,
            )
            if not ok:
                return
            speaker_role = dict(audio_roles)[role_label]

        rights_options = [
            "Select a rights basis...",
            "I own this media",
            "Licensed for this use",
            "Verified public domain",
            "Other authorized use",
        ]
        rights_label, ok = QInputDialog.getItem(
            self,
            "Confirm media rights",
            "Select the rights basis for this local copy:",
            rights_options,
            0,
            False,
        )
        if not ok:
            return
        rights_status = {
            rights_options[1]: "owned",
            rights_options[2]: "licensed",
            rights_options[3]: "public_domain",
            rights_options[4]: "authorized",
        }.get(rights_label)
        if rights_status is None:
            QMessageBox.warning(
                self,
                "Rights basis required",
                "Only import local media you own, have licensed, verified as public domain, "
                "or are otherwise authorized to use.",
            )
            return

        source_url, ok = QInputDialog.getText(
            self, "Asset source", "Source URL (optional):"
        )
        if not ok:
            return
        attribution, ok = QInputDialog.getText(
            self, "Asset attribution", "Required credit / attribution (if applicable):"
        )
        if not ok:
            return
        rights_notes, ok = QInputDialog.getText(
            self,
            "Rights details",
            "License terms or authorization details (optional):",
        )
        if not ok:
            return

        asset = self.project.add_asset(
            asset_type,
            file_path,
            source_url=source_url,
            rights_status=rights_status,
            rights_notes=rights_notes,
            attribution=attribution,
            speaker_role=speaker_role,
        )
        self.project.save()
        self.log(f"Added asset: {asset['id']} -> {asset['path']}")
        self.refresh_assets()

    def add_dropped_media(self, file_paths: list[str]):
        if self.project is None:
            QMessageBox.warning(
                self,
                "No project",
                "Create or open a project before dropping media into the asset panel.",
            )
            return

        for file_path in file_paths:
            mime_type, _ = mimetypes.guess_type(file_path)
            asset_type = next(
                (
                    media_type
                    for media_type in ("video", "audio", "image")
                    if mime_type and mime_type.startswith(f"{media_type}/")
                ),
                None,
            )
            if asset_type is None:
                QMessageBox.warning(
                    self,
                    "Unsupported media",
                    f"Could not identify this file as video, audio, or an image:\n{file_path}",
                )
                continue
            self.add_asset(asset_type, file_path=file_path)

    def on_asset_selected(self, item):
        self.selected_asset_id = item.data(Qt.ItemDataRole.UserRole)

    def refresh_assets(self):
        self.assets_list.clear()
        if self.project is None:
            return

        for asset in self.project.assets:
            state = " | working copy removed" if asset.get("local_copy_deleted") else ""
            role = (
                f" | voice: {asset['speaker_role']}"
                if asset.get("type") == "audio" and asset.get("speaker_role")
                else ""
            )
            display = (
                f"{asset['id']} | {asset['type']} | {Path(asset['path']).name}"
                f" | rights: {asset.get('rights_status', 'unverified')}"
                f" | release: {asset.get('release_status', 'unreviewed')}{role}{state}"
            )
            item = QListWidgetItem(display)
            item.setData(Qt.ItemDataRole.UserRole, asset["id"])
            self.assets_list.addItem(item)

    def review_selected_asset_release(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or load a project first.")
            return
        selected_items = self.assets_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(
                self, "No asset selected", "Select an asset to review first."
            )
            return

        asset_id = selected_items[0].data(Qt.ItemDataRole.UserRole)
        asset = self.project.get_asset_by_id(asset_id)
        if asset is None:
            QMessageBox.warning(self, "Asset unavailable", "The selected asset was not found.")
            return

        release_options = [
            ("Needs review", "unreviewed"),
            ("Safe for public release", "public_safe"),
            ("Redaction required before release", "redaction_required"),
            ("Private archive only", "private_archive"),
        ]
        release_labels = [label for label, _status in release_options]
        current_release = asset.get("release_status", "unreviewed")
        release_index = next(
            (
                index
                for index, (_label, status) in enumerate(release_options)
                if status == current_release
            ),
            0,
        )
        release_label, accepted = QInputDialog.getItem(
            self,
            "Review asset release",
            "Choose only after reviewing rights and public-release suitability:",
            release_labels,
            release_index,
            False,
        )
        if not accepted:
            return
        release_status = dict((label, status) for label, status in release_options)[release_label]

        if release_status == "redaction_required":
            redaction_status = "required"
        else:
            redaction_options = [
                ("Not reviewed", "not_reviewed"),
                ("Not required", "not_required"),
                ("Required", "required"),
                ("Applied and reviewed", "applied"),
            ]
            redaction_labels = [label for label, _status in redaction_options]
            current_redaction = asset.get("redaction_status", "not_reviewed")
            redaction_index = next(
                (
                    index
                    for index, (_label, status) in enumerate(redaction_options)
                    if status == current_redaction
                ),
                0,
            )
            redaction_label, accepted = QInputDialog.getItem(
                self,
                "Review asset redaction",
                "Confirm whether redaction is required or has been applied:",
                redaction_labels,
                redaction_index,
                False,
            )
            if not accepted:
                return
            redaction_status = dict(
                (label, status) for label, status in redaction_options
            )[redaction_label]

        try:
            self.project.set_asset_release_review(
                asset_id, release_status, redaction_status
            )
            self.project.save()
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Could not save asset review", str(exc))
            return

        self.refresh_assets()
        self.log(
            f"Updated release review for {Path(asset['path']).name}: "
            f"{release_status}, redaction {redaction_status}."
        )

    def refresh_timeline(self):
        self.timeline_table.setRowCount(0)
        if self.project is None:
            return

        for item in self.project.timeline:
            asset_id = item.get("asset_id")
            asset = self.project.get_asset_by_id(asset_id) if asset_id else None
            if item.get("role") == "placeholder":
                scene = next(
                    (
                        scene for scene in self.project.scenes
                        if scene.get("id") == item.get("scene_id")
                    ),
                    {},
                )
                asset_label = f"[FOOTAGE NEEDED] {scene.get('title', 'Scene')}"
            elif asset is None:
                continue
            else:
                asset_label = f"{asset['id']} ({asset['type']})"

            row = self.timeline_table.rowCount()
            self.timeline_table.insertRow(row)
            self.timeline_table.setItem(row, 0, QTableWidgetItem(asset_label))
            self.timeline_table.setItem(row, 1, QTableWidgetItem(item.get("role", "video")))
            self.timeline_table.setItem(row, 2, QTableWidgetItem(str(item["start"])))
            self.timeline_table.setItem(row, 3, QTableWidgetItem(str(item["duration"])))

    def add_selected_asset_to_timeline(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create a project first.")
            return

        if self.selected_asset_id is None:
            QMessageBox.warning(self, "No asset selected", "Select an asset first.")
            return

        asset = self.project.get_asset_by_id(self.selected_asset_id)
        if asset is None:
            return

        start, ok_start = QInputDialog.getDouble(self, "Start time", "Start (seconds):", 0.0, 0.0, 99999.0, 2)
        if not ok_start:
            return

        duration, ok_dur = QInputDialog.getDouble(self, "Duration", "Duration (seconds):", 5.0, 0.1, 99999.0, 2)
        if not ok_dur:
            return

        if asset["type"] == "audio":
            role = {
                "karma": "narration",
                "anon": "narration",
                "justice": "narration",
                "evidence": "evidence_audio",
                "music": "music",
            }.get(asset.get("speaker_role"))
            if role is None:
                QMessageBox.warning(
                    self,
                    "Audio role required",
                    "Classify this audio as Karma, Anon, Justice, evidence, or music first.",
                )
                return
        else:
            role = "video"
        self.project.add_timeline_item(self.selected_asset_id, start, duration, role=role)
        self.project.save()
        self.log(f"Added {self.selected_asset_id} at {start}s for {duration}s")
        self.refresh_timeline()

    def apply_jinxd_production(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create or open a project first.")
            return

        saved_root = self.project.case_info.get("jinxd_library_root")
        suggested_root = Path(saved_root) if saved_root else default_library_root()
        library_root = QFileDialog.getExistingDirectory(
            self,
            "Select JiN-Xd Production Library",
            str(suggested_root),
        )
        if not library_root:
            return

        try:
            plan = build_episode_plan(self.project, library_root)
        except (OSError, ValueError, ProductionMediaError) as exc:
            QMessageBox.critical(self, "V13.6 media check failed", str(exc))
            return

        media_paths = {
            entry["path"]
            for entry in plan["sequence"]
            if entry["kind"] == "segment"
        }
        media_paths.update(
            entry["broll"]["path"]
            for entry in plan["sequence"]
            if entry["kind"] == "scene" and entry.get("broll")
        )
        missing_broll = len(plan["unmatched_scenes"])
        summary = (
            f"V13.6 will sequence the case-specific Why Watch hook, selected host opening, recognition, "
            f"{len(plan['scenes'])} reviewed scenes, evidence-driven host commentary, "
            "the Tracker/Terminal editorial clips, and the selected approved outro.\n\n"
            f"{sum(1 for entry in plan['sequence'] if entry['kind'] == 'scene' and entry.get('broll'))} "
            f"scenes have topic-matched landscape B-roll; {missing_broll} remain without a match "
            "and will use an already-cleared scene asset or a footage-needed placeholder.\n\n"
            "Selected media will be linked from the library, not copied. Confirm that you have "
            "permission to use every selected host and B-roll asset."
        )
        if plan["missing_breakins"]:
            summary += (
                f"\n\nOther break-in variants not found: {len(plan['missing_breakins'])}. "
                "These optional variants are not required for the evidence-driven sequence."
            )
        answer = QMessageBox.question(
            self,
            "Review V13.6 production sequence",
            summary,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        rights_options = [
            "Select a rights basis...",
            "I own this media",
            "Licensed for this use",
            "Verified public domain",
            "Other authorized use",
        ]
        rights_label, ok = QInputDialog.getItem(
            self,
            "Confirm V13.6 media rights",
            "Choose the rights basis that applies to all selected media:",
            rights_options,
            0,
            False,
        )
        if not ok:
            return
        rights_status = {
            rights_options[1]: "owned",
            rights_options[2]: "licensed",
            rights_options[3]: "public_domain",
            rights_options[4]: "authorized",
        }.get(rights_label)
        if rights_status is None:
            QMessageBox.warning(
                self,
                "Rights basis required",
                "A rights basis is required before the production sequence can use these files.",
            )
            return

        rights_notes = "Rights basis confirmed by the producer for V13.6 sequence use."
        try:
            for media_path in sorted(media_paths):
                registered = next(
                    (
                        asset for asset in self.project.assets
                        if asset.get("type") == "video"
                        and str(Path(asset.get("path", "")).resolve())
                        == str(Path(media_path).resolve())
                    ),
                    None,
                )
                if registered is None:
                    self.project.add_asset(
                        "video",
                        media_path,
                        rights_status=rights_status,
                        rights_notes=rights_notes,
                        copy_to_project=False,
                    )
                else:
                    registered["rights_status"] = rights_status
                    registered["rights_notes"] = rights_notes

            missing = self.project.build_jinxd_timeline(plan)
            self.project.case_info["jinxd_library_root"] = str(
                Path(library_root).expanduser().resolve()
            )
            self.project.case_info["jinxd_production_version"] = "13.6"
            self.project.save()
        except (OSError, ValueError, KeyError) as exc:
            QMessageBox.critical(self, "Could not apply V13.6 sequence", str(exc))
            return

        self.refresh_assets()
        self.refresh_timeline()
        self.log(
            f"Applied JiN-Xd V13.6 sequence: {len(media_paths)} library references, "
            f"{len(missing)} scene(s) still need cleared footage."
        )
        QMessageBox.information(
            self,
            "V13.6 sequence ready",
            f"Applied the V13.6 host handoffs, topic-matched B-roll, blueprint-timed host commentary, "
            f"Tracker/Terminal editorial, glass HUD scene cards, and trio outro.\n\n"
            f"{len(missing)} scene(s) still have a labeled footage-needed placeholder. "
            "Review them and confirm the evidence timing before rendering.",
        )

    def remove_selected_timeline_row(self):
        row = self.timeline_table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No row selected", "Select a row in the timeline.")
            return

        self.project.remove_timeline_item(row)
        self.project.save()
        self.log(f"Removed timeline row {row}")
        self.refresh_timeline()

    def preview_selected(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create a project first.")
            return

        if self.selected_asset_id is None:
            QMessageBox.warning(self, "No asset selected", "Select an asset from the list.")
            return

        asset = self.project.get_asset_by_id(self.selected_asset_id)
        if asset is None:
            return

        path = asset["path"]
        if not Path(path).exists():
            QMessageBox.warning(self, "Missing file", "The selected file no longer exists.")
            return

        self.media_player.setSource(QUrl.fromLocalFile(path))
        self.media_player.setVideoOutput(self.video_widget)
        self.media_player.play()

    def record_narration(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create a project first.")
            return

        speaker, ok = QInputDialog.getItem(
            self,
            "Choose narrator",
            "Record narration as one of the approved host voices:",
            ["Karma", "Anon", "Justice"],
            0,
            False,
        )
        if not ok:
            return
        duration, ok = QInputDialog.getDouble(self, "Narration length", "Seconds:", 30.0, 1.0, 600.0, 2)
        if not ok:
            return

        output_path = str(Path(self.project.root) / ".recording_temp.wav")
        try:
            record_narration(output_path, duration_seconds=duration)
            self.project.add_asset(
                "audio",
                output_path,
                rights_status="owned",
                speaker_role=speaker.lower(),
                release_status="public_safe",
                redaction_status="not_required",
                sensitivity_level="general",
            )
            Path(output_path).unlink(missing_ok=True)
            self.project.save()
            self.log("Saved narration as an app-managed, locally recorded asset.")
            self.refresh_assets()
        except Exception as exc:
            Path(output_path).unlink(missing_ok=True)
            self.log(f"Recording failed: {exc}")
            QMessageBox.critical(self, "Recording failed", str(exc))

    def generate_subtitles(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create a project first.")
            return

        if self.project.scenes:
            subtitle_path = build_project_subtitles(
                self.project,
                str(self.project.root),
            )
        else:
            script = self.script_box.toPlainText().strip()
            subtitle_scenes = [line.strip() for line in script.splitlines() if line.strip()]
            if not subtitle_scenes:
                QMessageBox.warning(self, "No script", "Paste a script or add timed scenes first.")
                return
            subtitle_path = build_subtitles(subtitle_scenes, str(self.project.root))

        self.project.case_info["captions_reviewed"] = False
        editor_dialog = QDialog(self)
        editor_dialog.setWindowTitle("Review and edit episode captions")
        editor_layout = QVBoxLayout(editor_dialog)
        editor_layout.addWidget(QLabel(
            "Check every word, speaker, and timestamp against the rendered audio and picture. "
            "Add the exact spoken words for the Karma-to-Justice opening handoff; do not guess. "
            "Captions render as white outlined text without a background box."
        ))
        caption_editor = QTextEdit(editor_dialog)
        caption_editor.setPlainText(
            Path(subtitle_path).read_text(encoding="utf-8")
        )
        editor_layout.addWidget(caption_editor)
        action_row = QHBoxLayout()
        save_button = QPushButton("Save and mark reviewed")
        cancel_button = QPushButton("Cancel")
        save_button.clicked.connect(editor_dialog.accept)
        cancel_button.clicked.connect(editor_dialog.reject)
        action_row.addWidget(save_button)
        action_row.addWidget(cancel_button)
        editor_layout.addLayout(action_row)

        if editor_dialog.exec() != QDialog.DialogCode.Accepted:
            self.project.save()
            return
        caption_content = caption_editor.toPlainText().replace("\r\n", "\n").strip()
        try:
            validate_srt(caption_content)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid captions", str(exc))
            return
        Path(subtitle_path).write_text(caption_content + "\n", encoding="utf-8")
        self.project.case_info["captions_reviewed"] = True
        self.project.save()
        self.log(f"Reviewed captions saved: {subtitle_path}")
        QMessageBox.information(self, "Captions reviewed", f"Saved to:\n{subtitle_path}")

    def format_time(self, seconds: float) -> str:
        total = int(seconds * 1000)
        hours = total // 3600000
        minutes = (total % 3600000) // 60000
        secs = (total % 60000) // 1000
        ms = total % 1000
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"

    def render_video(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create a project first.")
            return
        if self.project.case_info.get("managed_newsroom"):
            blockers = write_report(self.project)["release_blockers"]
            if not any(item.get("role") == "opening_notice" or (
                    item.get("role") == "production_interstitial"
                    and item.get("embedded_opening_notice") is True
                    and item.get("start") == 0
                    and (self.project.get_asset_by_id(item.get("asset_id")) or {}).get("path", "").endswith("JINXD_Episode_Opening_V5_Diamond.mp4")
                ) for item in self.project.timeline):
                blockers.append("Approved opening notice/host sequence missing. Apply JiN-Xd production.")
            if blockers:
                QMessageBox.warning(self, "Production incomplete", "\n".join(blockers))
                return
        if not self._captions_ready_for_release():
            return

        if self.project.case_info.get("jinxd_production_version") == "13.6":
            visual_duration = max((float(item["start"]) + float(item["duration"])
                                   for item in self.project.timeline
                                   if item.get("role") in {"video", "gap_mode", "production_interstitial", "opening_notice", "placeholder"}), default=0.0)
            if visual_duration < runtime_floor(self.project) or any(item.get("role") == "placeholder" for item in self.project.timeline):
                QMessageBox.warning(self, "Production not ready",
                    "Full documentaries need 30 minutes of planned picture; reviewed urgent reports may be shorter. No footage-needed placeholders. "
                    "Research more evidence or use verified, clearly labeled reconstruction; do not pad the runtime.")
                return
            if not any(item.get("role") == "opening_notice" or (
                    item.get("role") == "production_interstitial"
                    and item.get("embedded_opening_notice") is True
                    and item.get("start") == 0
                    and (self.project.get_asset_by_id(item.get("asset_id")) or {}).get("path", "").endswith("JINXD_Episode_Opening_V5_Diamond.mp4")
                ) for item in self.project.timeline):
                QMessageBox.warning(self, "Opening notice missing", "Rebuild the production timeline before rendering.")
                return
        output_path = str(Path(self.project.root) / "output" / "final_video.mp4")

        try:
            self.project.save()
            render_project(self.project, output_path)
            write_receipt(self.project, output_path)
            self.log(f"Rendered video: {output_path}; starting verified Drive archive.")
            self.start_drive_archive(output_path)
        except Exception as exc:
            self.log(f"Render failed: {exc}")
            QMessageBox.critical(self, "Render failed", str(exc))

    def start_drive_archive(self, rendered_path: str):
        if self.project is None:
            return
        project_root = str(self.project.root.resolve())
        task = _DriveArchiveTask(project_root, rendered_path)
        task.signals.completed.connect(self.finish_drive_archive)
        task.signals.failed.connect(self.fail_drive_archive)
        task.signals.completed.connect(lambda _: self._release_fetch_task(task))
        task.signals.failed.connect(lambda _: self._release_fetch_task(task))
        self.fetch_tasks.append(task)

        progress = QProgressDialog(
            "Uploading the episode package to Google Drive and verifying every file...",
            "",
            0,
            0,
            self,
        )
        progress.setWindowTitle("Google Drive archive")
        progress.setCancelButton(None)
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        self.drive_archive_progress = progress
        progress.show()
        self.fetch_pool.start(task)

    def _close_drive_archive_progress(self):
        if self.drive_archive_progress is not None:
            self.drive_archive_progress.close()
            self.drive_archive_progress.deleteLater()
            self.drive_archive_progress = None

    def finish_drive_archive(self, completed):
        self._close_drive_archive_progress()
        project_root, result = completed
        if self.project and str(self.project.root.resolve()) == project_root:
            self.project = Project.load(project_root)
            self.refresh_assets()
            self.refresh_timeline()
        message = (
            f"Drive archive verified for {result['episode_name']}: "
            f"{result['verified_files']} file(s). "
            "Local working copies retained pending complete delivery verification."
        )
        self.log(message)
        QMessageBox.information(self, "Episode archived to Drive", message)

    def fail_drive_archive(self, message):
        self._close_drive_archive_progress()
        self.log(
            f"Google Drive archive failed; no working assets were deleted: {message}"
        )
        QMessageBox.critical(
            self,
            "Google Drive archive failed",
            f"{message}\n\nLocal working assets were retained.",
        )

    def _captions_ready_for_release(self):
        if not self.project.case_info.get("captions_reviewed"):
            QMessageBox.warning(
                self,
                "Captions need review",
                "Review and approve the captions against the audio and picture before final render, upload, or cleanup.",
            )
            return False
        captions_path = self.project.root / "captions.srt"
        try:
            validate_srt(captions_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(
                self,
                "Captions are unavailable or invalid",
                f"Review and save a valid captions file first.\n\n{exc}",
            )
            return False
        return True

    def show_delivery_status(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Open an episode first.")
            return
        try:
            from delivery_status import status
            report = status(self.project)
        except Exception as exc:
            QMessageBox.warning(self, "Delivery status unavailable", str(exc))
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("JiN-Xd · Delivery status")
        dialog.resize(780, 520)
        layout = QVBoxLayout(dialog)
        detail = QTextEdit()
        detail.setReadOnly(True)
        detail.setPlainText(json.dumps(report, indent=2, ensure_ascii=False))
        layout.addWidget(detail)
        close = QPushButton("Close")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.exec()

    def upload_video(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create a project first.")
            return
        if self.project.case_info.get("managed_newsroom"):
            blockers = write_report(self.project)["release_blockers"]
            if blockers:
                QMessageBox.warning(self, "Release held", "\n".join(blockers))
                return
        video_path = Path(self.project.root) / "output" / "final_video.mp4"
        if not video_path.is_file():
            QMessageBox.warning(
                self,
                "Final video not found",
                "Render this project's final video before uploading.",
            )
            return
        if not self._captions_ready_for_release():
            return
        if self.project.case_info.get("managed_newsroom"):
            try:
                verify_receipt(self.project, video_path)
            except Exception as exc:
                QMessageBox.warning(self, "Render verification required", str(exc))
                return
        release_blockers = self.project.public_release_blockers()
        if release_blockers:
            QMessageBox.warning(
                self,
                "Assets need release review",
                "Resolve asset release and redaction statuses before uploading:\n\n"
                + "\n".join(f"- {blocker}" for blocker in release_blockers[:12]),
            )
            return

        if self.fetch_tasks:
            QMessageBox.information(self, "Job active", "Finish the current job before delivery.")
            return
        from delivery_metadata import build_metadata
        channel = self.project.case_info.get("youtube_channel_id") or os.environ.get("JINXD_YOUTUBE_CHANNEL_ID", "")
        channel, ok = QInputDialog.getText(self, "YouTube destination",
            "Exact YouTube channel ID (UC…):", text=channel)
        if not ok:
            return
        if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", channel.strip()):
            QMessageBox.warning(self, "Channel required", "Enter the exact channel ID from YouTube Studio.")
            return
        channel = channel.strip()
        # Persist reviewed metadata for idempotent resume; no new upload after uncertain result.
        metadata_path = self.project.root / "output" / "youtube_metadata_review.json"
        if metadata_path.is_file():
            try:
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                QMessageBox.warning(self, "Metadata unavailable", "Review the saved metadata file.")
                return
        else:
            metadata = build_metadata(self.project)
        edited, ok = QInputDialog.getMultiLineText(self, "Review YouTube metadata",
            "Review title, description, source links and tags. The upload remains PRIVATE.",
            json.dumps(metadata, indent=2, ensure_ascii=False))
        if not ok:
            return
        try:
            metadata = json.loads(edited)
            if not isinstance(metadata, dict) or not all(k in metadata for k in ("title","description","tags")):
                raise ValueError("Metadata needs title, description and tags.")
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid metadata", str(exc))
            return
        answer = QMessageBox.question(self, "Confirm private delivery",
            "Confirm the title, description, citations and tags are reviewed for this episode. "
            "Send only a private video to the configured channel, or resume the existing delivery?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        metadata["reviewed"] = True
        metadata_path.parent.mkdir(exist_ok=True, parents=True)
        temp = metadata_path.with_suffix(".tmp")
        temp.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
        temp.replace(metadata_path)
        self.project.case_info["youtube_channel_id"] = channel
        self.project.save()
        video_path = str(video_path)
        task = _YouTubeUploadTask(str(self.project.root), channel, metadata)
        task.signals.progress.connect(self.update_youtube_upload_progress)
        task.signals.completed.connect(
            lambda result: self.finish_youtube_upload(result, video_path, task)
        )
        task.signals.failed.connect(
            lambda message: self.fail_youtube_upload(message, task)
        )
        self.fetch_tasks.append(task)

        progress = QProgressDialog(
            "Preparing YouTube upload...",
            "",
            0,
            100,
            self,
        )
        progress.setWindowTitle("YouTube upload")
        progress.setCancelButton(None)
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.setAutoReset(False)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        self.youtube_upload_progress = progress
        progress.show()
        self.log(f"Uploading video to YouTube: {video_path}")
        self.fetch_pool.start(task)

    def update_youtube_upload_progress(self, fraction):
        progress = self.youtube_upload_progress
        if progress is None:
            return
        percent = int(max(0.0, min(1.0, float(fraction))) * 100)
        progress.setLabelText(f"Uploading to YouTube... {percent}%")
        progress.setValue(percent)

    def _close_youtube_upload_progress(self):
        if self.youtube_upload_progress is not None:
            self.youtube_upload_progress.close()
            self.youtube_upload_progress.deleteLater()
            self.youtube_upload_progress = None

    def finish_youtube_upload(self, result, video_path, task):
        self._release_fetch_task(task)
        self._close_youtube_upload_progress()
        video_id = result.get("remote_id")
        state = result.get("state", "unknown")
        message = f"Private delivery: {state}."
        if video_id:
            message += f"\n\nhttps://youtu.be/{video_id}"
        if state != "private_verified":
            message += "\n\nProcessing or caption verification is pending. Use Upload to YouTube again to reconcile the existing delivery, not create a duplicate."
        else:
            message += "\n\nPrivate video and caption track verified. No public publication performed."
        self.log(message)
        QMessageBox.information(self, "YouTube delivery status", message)

    def fail_youtube_upload(self, message, task):
        self._release_fetch_task(task)
        self._close_youtube_upload_progress()
        self.log(f"YouTube upload failed: {message}")
        QMessageBox.critical(self, "Upload failed", message)


def main():
    app = QApplication([])
    window = ProductionStudio()
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
