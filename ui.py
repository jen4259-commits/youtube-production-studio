from pathlib import Path

from PyQt6.QtCore import QUrl, Qt
from PyQt6.QtMultimedia import QMediaPlayer
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtWidgets import (
    QApplication,
    QHeaderView,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QFileDialog,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from narration import record_narration
from project_manager import Project
from render import render_project
from subtitles import build_subtitles
from youtube_upload import upload_to_youtube


class ProductionStudio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YouTube Production Studio")
        self.resize(1300, 900)

        self.project = None
        self.selected_asset_id = None

        self.media_player = QMediaPlayer()
        self.video_widget = QVideoWidget()

        self.central = QWidget()
        self.setCentralWidget(self.central)
        self.main_layout = QVBoxLayout(self.central)

        top_row = QHBoxLayout()
        self.project_name_input = QLineEdit("my_first_project")
        top_row.addWidget(QLabel("Project"))
        top_row.addWidget(self.project_name_input)

        create_btn = QPushButton("Create Project")
        create_btn.clicked.connect(self.create_project)
        top_row.addWidget(create_btn)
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

        record_btn = QPushButton("Record Narration")
        record_btn.clicked.connect(self.record_narration)
        action_row.addWidget(record_btn)

        subtitles_btn = QPushButton("Generate Subtitles")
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
        assets_layout.addWidget(QLabel("Assets"))
        self.assets_list = QListWidget()
        self.assets_list.itemClicked.connect(self.on_asset_selected)
        assets_layout.addWidget(self.assets_list)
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
        self.main_layout.addWidget(self.status)

    def log(self, msg: str):
        self.status.append(msg)

    def create_project(self):
        name = self.project_name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing project name", "Please fill in a project name.")
            return

        base_dir = str(Path("projects") / name)
        Path(base_dir).mkdir(parents=True, exist_ok=True)

        self.project = Project(name=name, base_dir=base_dir)
        self.project.save()
        self.log(f"Created project: {base_dir}")
        self.refresh_assets()
        self.refresh_timeline()

    def add_asset(self, asset_type: str):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create a project first.")
            return

        file_path, _ = QFileDialog.getOpenFileName(self, f"Select {asset_type}", "", "All Files (*)")
        if not file_path:
            return

        asset = self.project.add_asset(asset_type, file_path)
        self.project.save()
        self.log(f"Added asset: {asset['id']} -> {asset['path']}")
        self.refresh_assets()

    def on_asset_selected(self, item):
        self.selected_asset_id = item.data(Qt.ItemDataRole.UserRole)

    def refresh_assets(self):
        self.assets_list.clear()
        if self.project is None:
            return

        for asset in self.project.assets:
            display = f"{asset['id']} | {asset['type']} | {Path(asset['path']).name}"
            item = QListWidgetItem(display)
            item.setData(Qt.ItemDataRole.UserRole, asset["id"])
            self.assets_list.addItem(item)

    def refresh_timeline(self):
        self.timeline_table.setRowCount(0)
        if self.project is None:
            return

        for item in self.project.timeline:
            asset = self.project.get_asset_by_id(item["asset_id"])
            if asset is None:
                continue

            row = self.timeline_table.rowCount()
            self.timeline_table.insertRow(row)
            self.timeline_table.setItem(row, 0, QTableWidgetItem(f"{asset['id']} ({asset['type']})"))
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

        role = "narration" if asset["type"] == "audio" else "video"
        self.project.add_timeline_item(self.selected_asset_id, start, duration, role=role)
        self.project.save()
        self.log(f"Added {self.selected_asset_id} at {start}s for {duration}s")
        self.refresh_timeline()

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

        duration, ok = QInputDialog.getDouble(self, "Narration length", "Seconds:", 30.0, 1.0, 600.0, 2)
        if not ok:
            return

        output_path = str(Path(self.project.root) / "assets" / "narration.wav")
        try:
            record_narration(output_path, duration_seconds=duration)
            self.project.add_asset("audio", output_path)
            self.project.save()
            self.log(f"Saved narration: {output_path}")
            self.refresh_assets()
        except Exception as exc:
            self.log(f"Recording failed: {exc}")
            QMessageBox.critical(self, "Recording failed", str(exc))

    def generate_subtitles(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create a project first.")
            return

        script = self.script_box.toPlainText().strip()
        if not script:
            QMessageBox.warning(self, "No script", "Paste your script first.")
            return

        lines = [line.strip() for line in script.splitlines() if line.strip()]
        if not lines:
            QMessageBox.warning(self, "Empty script", "Your script is empty.")
            return

        out_dir = Path("subtitles")
        out_dir.mkdir(parents=True, exist_ok=True)
        subtitle_path = str(out_dir / "captions.srt")

        entries = []
        start_time = 0.0
        for idx, text in enumerate(lines, 1):
            end_time = start_time + 4.0
            entries.append({
                "index": idx,
                "start": self.format_time(start_time),
                "end": self.format_time(end_time),
                "text": text,
            })
            start_time = end_time

        with open(subtitle_path, "w", encoding="utf-8") as f:
            for item in entries:
                f.write(f"{item['index']}\n{item['start']} --> {item['end']}\n{item['text']}\n\n")

        self.log(f"Subtitles created: {subtitle_path}")
        QMessageBox.information(self, "Subtitles ready", f"Saved to:\n{subtitle_path}")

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

        output_path = str(Path("output") / "final_video.mp4")
        Path("output").mkdir(parents=True, exist_ok=True)

        try:
            render_project(self.project, output_path)
            self.log(f"Rendered video: {output_path}")
            QMessageBox.information(self, "Render complete", f"Saved to:\n{output_path}")
        except Exception as exc:
            self.log(f"Render failed: {exc}")
            QMessageBox.critical(self, "Render failed", str(exc))

    def upload_video(self):
        if self.project is None:
            QMessageBox.warning(self, "No project", "Create a project first.")
            return

        video_path, _ = QFileDialog.getOpenFileName(self, "Select final video", "output", "Video Files (*.mp4)")
        if not video_path:
            return

        title = self.project_name_input.text().strip() or "My channel video"
        description = "Created using a custom automated video production workflow."

        try:
            upload_to_youtube(video_path, title, description, privacy_status="private")
            self.log(f"Upload started for: {video_path}")
            QMessageBox.information(self, "Upload started", "YouTube upload has begun.")
        except Exception as exc:
            self.log(f"YouTube upload failed: {exc}")
            QMessageBox.critical(self, "Upload failed", str(exc))


def main():
    app = QApplication([])
    window = ProductionStudio()
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
