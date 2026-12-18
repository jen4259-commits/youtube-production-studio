#!/opt/homebrew/bin/python3
"""
02_showrunner_parser.py — Fountain Screenplay Parser & Local MLX/Ollama Showrunner ($0.00)
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

_spec = importlib.util.spec_from_file_location(
    "zero_cost_enforcer",
    Path(__file__).resolve().parent / "01_zero_cost_enforcer.py",
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
CloudStorageRouter = _mod.CloudStorageRouter
query_local_llm = _mod.query_local_llm
safe_slug = _mod.safe_slug


@dataclass
class DialogueBeat:
    character: str
    parenthetical: str
    text: str
    estimated_sec: float


@dataclass
class FountainScene:
    scene_number: int
    heading: str
    location: str
    time_of_day: str
    action: List[str] = field(default_factory=list)
    dialogue: List[DialogueBeat] = field(default_factory=list)


def parse_fountain_script(fountain_text: str) -> Dict[str, Any]:
    lines = fountain_text.splitlines()
    metadata: Dict[str, str] = {}
    scenes: List[FountainScene] = []
    idx = 0

    while idx < len(lines):
        raw = lines[idx].strip()
        if not raw:
            idx += 1
            if metadata:
                break
            continue
        if ":" in raw and not raw.upper().startswith(("INT.", "EXT.", "INT./EXT.", "I/E.")):
            k, v = raw.split(":", 1)
            metadata[k.strip().lower()] = v.strip()
            idx += 1
        else:
            break

    heading_re = re.compile(r"^(INT\.|EXT\.|INT\./EXT\.|I/E\.)\s+(.+)$", re.I)
    char_re = re.compile(r"^[A-Z][A-Z0-9 _\-\.]{1,35}(\s*\([^)]+\))?$")
    current_scene: Optional[FountainScene] = None

    while idx < len(lines):
        line = lines[idx].strip()
        if not line:
            idx += 1
            continue

        m_head = heading_re.match(line)
        if m_head:
            body = m_head.group(2).strip()
            loc, tod = body.rsplit(" - ", 1) if " - " in body else (body, "UNSPECIFIED")
            current_scene = FountainScene(len(scenes) + 1, line, loc.strip(), tod.strip())
            scenes.append(current_scene)
            idx += 1
            continue

        if current_scene is None:
            current_scene = FountainScene(1, "INT. STUDIO STAGE - DAY", "STUDIO STAGE", "DAY")
            scenes.append(current_scene)

        if char_re.match(line) and idx + 1 < len(lines) and lines[idx + 1].strip():
            character = re.sub(r"\s*\([^)]+\)$", "", line).strip()
            idx += 1
            parenthetical = ""
            if idx < len(lines) and lines[idx].strip().startswith("(") and lines[idx].strip().endswith(")"):
                parenthetical = lines[idx].strip()[1:-1]
                idx += 1
            speech_parts: List[str] = []
            while idx < len(lines) and lines[idx].strip():
                speech_parts.append(lines[idx].strip())
                idx += 1
            speech = " ".join(speech_parts)
            est_sec = round(max(1.5, max(1, len(speech.split())) / 2.4), 2)
            current_scene.dialogue.append(DialogueBeat(character, parenthetical, speech, est_sec))
            continue

        current_scene.action.append(line)
        idx += 1

    return {
        "metadata": metadata,
        "scene_count": len(scenes),
        "dialogue_beat_count": sum(len(s.dialogue) for s in scenes),
        "estimated_duration_sec": round(sum(b.estimated_sec for s in scenes for b in s.dialogue), 2),
        "scenes": [asdict(s) for s in scenes],
    }


def draft_and_parse_episode(title: str, premise: str, router: CloudStorageRouter) -> Dict[str, Any]:
    bible_path = Path(__file__).resolve().parent.parent / "netflix_studio_engine" / "SHOW_BIBLE_FOUNDER_EDITORIAL_LOCK.md"
    bible = bible_path.read_text(encoding="utf-8")
    prompt = (
        "Draft an evidence-grounded investigative Fountain screenplay using the supplied case material. "
        "Follow the founder Show Bible. Use appropriate hosts, source-linked exhibit and camera cues, "
        "and natural dialogue. Account for all mandatory segments; mark missing evidence and never invent facts. "
        "Include archival footage durations; narration is not the entire runtime. "
        "Do not treat this draft as editorially cleared.\n\n"
        f"SHOW BIBLE:\n{bible}\n\nTitle: {title}\nCase material: {premise}"
    )
    fountain_out = query_local_llm(prompt, max_tokens=8192).strip()
    parsed_candidate = parse_fountain_script(fountain_out)
    if not re.search(r"(?m)^\\s*(?:INT\\.|EXT\\.|INT\\./EXT\\.|I/E\\.)", fountain_out, re.I) or not parsed_candidate["dialogue_beat_count"]:
        raise RuntimeError("Showrunner returned no usable screenplay; retry with verified case material. No synthetic fallback.")
    
    slug = safe_slug(title)
    scripts_dir = router.subdir("01_SCRIPTS_AND_BIBLE")
    fountain_path = scripts_dir / f"{slug}.fountain"
    fountain_path.write_text(fountain_out, encoding="utf-8")

    parsed = parse_fountain_script(fountain_out)
    parsed_path = scripts_dir / f"{slug}_parsed.json"
    parsed_path.write_text(json.dumps(parsed, indent=2), encoding="utf-8")
    return {"slug": slug, "fountain_path": str(fountain_path), "parsed_path": str(parsed_path), "parsed": parsed}


if __name__ == "__main__":
    title = sys.argv[1] if len(sys.argv) > 1 else "Harbor Dispatch Discrepancy"
    premise = sys.argv[2] if len(sys.argv) > 2 else "At 02:14 AM dispatch logged a call twelve minutes after gate entry."
    res = draft_and_parse_episode(title, premise, CloudStorageRouter())
    print(json.dumps({"slug": res["slug"], "fountain": res["fountain_path"], "parsed": res["parsed_path"]}, indent=2))
