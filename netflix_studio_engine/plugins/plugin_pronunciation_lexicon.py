#!/usr/bin/env python3
"""
JiN-Xd Adaptive Plugin: Pronunciation & Brand Lexicon Pre-Flight
Rules: N35 (Phonetic Override Lexicon), L89 (Pronunciation Pre-Flight).
Splits TTS-ready phonetics (e.g. 'JiN-Xd' -> 'Jinxed') from Caption-ready brand spelling.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, Tuple

TTS_OVERRIDES = [
    (re.compile(r"\bJiN-Xd\b", re.IGNORECASE), "Jinxed"),
    (re.compile(r"\bJynxed\b", re.IGNORECASE), "Jinxed"),
    (re.compile(r"\bAnan\b", re.IGNORECASE), "Anon"),
    (re.compile(r"\bFOIA\b"), "FOY-uh"),
    (re.compile(r"\bCAD\b"), "C-A-D"),
    (re.compile(r"\bBWC\b"), "body-worn camera"),
]


def prepare_tts_text(text: str) -> Tuple[str, Dict[str, int]]:
    counts: Dict[str, int] = {}
    out = text
    for pat, rep in TTS_OVERRIDES:
        out, n = pat.subn(rep, out)
        if n:
            counts[rep] = counts.get(rep, 0) + n
    return out, counts


def main() -> int:
    ap = argparse.ArgumentParser(description="JiN-Xd Pronunciation Lexicon Plugin")
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    src = Path(args.input).read_text(encoding="utf-8", errors="ignore")
    tts_text, counts = prepare_tts_text(src)
    Path(args.output).write_text(tts_text, encoding="utf-8")
    print(json.dumps({"status": "PASS", "output": args.output, "replacements": counts}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
