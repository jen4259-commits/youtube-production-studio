#!/opt/homebrew/bin/python3
"""
18_whisper_local_transcriber.py — Local Whisper large-v3-turbo Audio/Video Transcriber ($0.00 Local)
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

_spec = importlib.util.spec_from_file_location(
    "zero_cost_enforcer",
    Path(__file__).resolve().parent / "01_zero_cost_enforcer.py",
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
CloudStorageRouter = _mod.CloudStorageRouter
resolve_tool = _mod.resolve_tool
run_cli = _mod.run_cli
safe_slug = _mod.safe_slug


class LocalWhisperTranscriber:
    """Transcribes local recordings into .txt and .srt sidecars with zero cloud upload."""

    def __init__(self, router: CloudStorageRouter) -> None:
        self.voice_dir = router.subdir("02_VOICE_AND_LIPSYNC")

    @staticmethod
    def _fmt_ts(sec: float) -> str:
        h, m, s = int(sec // 3600), int((sec % 3600) // 60), int(sec % 60)
        ms = int((sec - int(sec)) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    def transcribe_file(self, media_path: Path) -> Dict[str, Any]:
        if not media_path.exists():
            return {"status": "file_not_found", "path": str(media_path)}

        slug = safe_slug(media_path.stem)
        out_srt = self.voice_dir / f"{slug}_transcribed.srt"
        out_txt = self.voice_dir / f"{slug}_transcript.txt"

        try:
            from faster_whisper import WhisperModel
            model = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
            segments, info = model.transcribe(str(media_path), beam_size=5, vad_filter=True)

            srt_lines: List[str] = []
            txt_lines: List[str] = []
            for idx, seg in enumerate(segments, start=1):
                clean = seg.text.strip()
                txt_lines.append(clean)
                srt_lines.append(f"{idx}\n{self._fmt_ts(seg.start)} --> {self._fmt_ts(seg.end)}\n{clean}\n")

            out_srt.write_text("\n".join(srt_lines), encoding="utf-8")
            out_txt.write_text("\n".join(txt_lines), encoding="utf-8")
            return {
                "status": "transcribed_faster_whisper",
                "language": info.language,
                "srt_path": str(out_srt),
                "txt_path": str(out_txt),
                "cost_usd": 0.0,
            }
        except ImportError:
            pass

        whisper_cli = resolve_tool("whisper") or resolve_tool("whisper-cli")
        if whisper_cli:
            run_cli([whisper_cli, str(media_path), "--model", "turbo", "--output_dir", str(self.voice_dir)], check=False)
            return {"status": "transcribed_whisper_cli", "binary": whisper_cli, "output_dir": str(self.voice_dir), "cost_usd": 0.0}

        return {
            "status": "install_required",
            "install_cmd": "python3 -m pip install faster-whisper",
            "cost_usd": 0.0,
        }


if __name__ == "__main__":
    transcriber = LocalWhisperTranscriber(CloudStorageRouter())
    if len(sys.argv) > 1:
        print(json.dumps(transcriber.transcribe_file(Path(sys.argv[1])), indent=2))
    else:
        print(json.dumps({"status": "ready", "usage": "python3 18_whisper_local_transcriber.py /path/to/audio.wav"}, indent=2))
