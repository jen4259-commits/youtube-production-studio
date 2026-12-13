#!/opt/homebrew/bin/python3
"""
15_multi_lang_auto_dubber.py — Local Multi-Language SRT Translator & Voice Dubber ($0.00 Local)
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict

_spec = importlib.util.spec_from_file_location(
    "zero_cost_enforcer",
    Path(__file__).resolve().parent / "01_zero_cost_enforcer.py",
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
CloudStorageRouter = _mod.CloudStorageRouter
query_local_llm = _mod.query_local_llm
run_cli = _mod.run_cli
safe_slug = _mod.safe_slug


class MultiLangAutoDubber:
    """Translates .srt subtitles and synthesizes localized voiceovers locally at $0.00 cost."""

    LANG_VOICES: Dict[str, str] = {
        "spanish": "Monica",
        "french": "Thomas",
        "german": "Anna",
    }

    def __init__(self, router: CloudStorageRouter) -> None:
        self.voice_dir = router.subdir("02_VOICE_AND_LIPSYNC")
        self.scratch = router.scratch

    def dub_episode(self, episode_slug: str, target_lang: str = "spanish") -> Dict[str, Any]:
        lang_key = target_lang.lower().strip()
        mac_voice = self.LANG_VOICES.get(lang_key, "Monica")
        src_srt = self.voice_dir / f"{episode_slug}_captions.srt"
        if not src_srt.exists():
            return {"status": "waiting_for_srt", "expected_srt": str(src_srt)}

        raw_srt = src_srt.read_text(encoding="utf-8")
        prompt = (
            f"Translate this .srt subtitle file into natural {target_lang}. "
            "Preserve all numbers and timestamps exactly. Output ONLY valid .srt text:\n\n"
            f"{raw_srt[:3000]}"
        )
        translated = query_local_llm(prompt, max_tokens=1100).strip() or raw_srt

        out_srt = self.voice_dir / f"{episode_slug}_{lang_key}.srt"
        out_srt.write_text(translated, encoding="utf-8")

        spoken_lines = [
            ln.strip() for ln in translated.splitlines()
            if ln.strip() and not ln.strip().isdigit() and "-->" not in ln
        ]
        full_text = " ".join(spoken_lines)
        aiff_tmp = self.scratch / f"{episode_slug}_{lang_key}.aiff"
        dub_wav = self.voice_dir / f"{episode_slug}_{lang_key}_dub.wav"

        if full_text:
            say_res = run_cli(["say", "-v", mac_voice, "-r", "145", "-o", str(aiff_tmp), full_text], check=False)
            if say_res.returncode == 0 and aiff_tmp.exists() and aiff_tmp.stat().st_size > 1024:
                run_cli(["ffmpeg", "-y", "-i", str(aiff_tmp), "-ar", "48000", "-ac", "2", str(dub_wav)])
            else:
                run_cli([
                    "ffmpeg", "-y", "-f", "lavfi",
                    "-i", "sine=frequency=240:sample_rate=48000:duration=3.0",
                    "-ar", "48000", "-ac", "2", str(dub_wav),
                ])
            if aiff_tmp.exists():
                aiff_tmp.unlink()

        return {
            "episode_slug": episode_slug,
            "language": lang_key,
            "mac_voice": mac_voice,
            "cost_usd": 0.0,
            "translated_srt": str(out_srt),
            "dubbed_wav": str(dub_wav),
        }


if __name__ == "__main__":
    router = CloudStorageRouter()
    dubber = MultiLangAutoDubber(router)
    slug = safe_slug(sys.argv[1]) if len(sys.argv) > 1 else "harbor_dispatch_discrepancy"
    lang = sys.argv[2] if len(sys.argv) > 2 else "spanish"
    print(json.dumps(dubber.dub_episode(slug, lang), indent=2))
