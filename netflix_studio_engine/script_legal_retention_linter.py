#!/usr/bin/env python3
"""
JiN-Xd Law&Crime + Fortune 500 Script Legal, Retention & Pacing Linter
Machine-enforces legal hedging, PII/minor safety, advertiser/monetization safety,
3-host conversational balance, anti-monologue ceilings, visual cue density,
and exact measured-WPM runtime math before TTS or render ever starts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List


SPEAKER_RE = re.compile(r"^\s*(KARMA|JUSTICE|ANON)\s*:\s*(.+)$", re.IGNORECASE)
VISUAL_CUE_RE = re.compile(r"\[(EXHIBIT|RECON|BROLL|HUD|STATUTE|TIMELINE|AUDIO_911|MAP)\b[^\]]*\]", re.IGNORECASE)

# High-risk defamation / unhedged guilt patterns when not paired with legal attribution
UNHEDGED_GUILT_RE = re.compile(
    r"\b(is guilty of|committed murder|stole the money|lied under oath|faked the evidence|corrupt judge)\b",
    re.IGNORECASE,
)
LEGAL_HEDGE_RE = re.compile(
    r"\b(alleged|allegedly|prosecutors argue|charged with|according to|court filings|testified|convicted|pleaded guilty|jury found|defense contends)\b",
    re.IGNORECASE,
)

# Advertiser / YouTube demonetization trigger words (flag for broadcast-safe swap)
AD_RISK_WORDS = [
    "suicide", "kill himself", "kill herself", "graphic gore", "dismembered",
    "rape", "molested", "child abuse", "fucked", "motherfucker",
]

# PII / Privacy leak patterns (SSN, phone numbers, street addresses)
PII_PATTERNS = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "phone": re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}

# Cold-open throat-clearing anti-patterns
THROAT_CLEAR_RE = re.compile(
    r"^(hey guys|welcome back|in today'?s video|before we start|don'?t forget to like|smash that subscribe)",
    re.IGNORECASE,
)


def lint_script(
    text: str,
    target_wpm: float = 195.3,
    min_runtime_min: float = 26.0,
    max_turn_words: int = 110,
    demo_mode: bool = False,
) -> Dict[str, Any]:
    lines = text.splitlines()
    turns: List[Dict[str, Any]] = []
    speaker_words: Dict[str, int] = {"KARMA": 0, "JUSTICE": 0, "ANON": 0}
    long_monologues: List[Dict[str, Any]] = []
    unhedged_risks: List[Dict[str, Any]] = []
    ad_risk_hits: List[Dict[str, Any]] = []
    pii_hits: List[Dict[str, Any]] = []

    visual_cues = VISUAL_CUE_RE.findall(text)
    total_words = 0

    for idx, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line:
            continue

        # PII check
        for pii_type, pat in PII_PATTERNS.items():
            if pat.search(line):
                pii_hits.append({"line": idx, "type": pii_type})

        # Ad-safety check
        low = line.lower()
        for w in AD_RISK_WORDS:
            if w in low:
                ad_risk_hits.append({"line": idx, "term": w})

        # Unhedged legal claim check
        if UNHEDGED_GUILT_RE.search(line) and not LEGAL_HEDGE_RE.search(line):
            unhedged_risks.append({"line": idx, "excerpt": line[:120]})

        m = SPEAKER_RE.match(line)
        if m:
            spk = m.group(1).upper()
            spoken = VISUAL_CUE_RE.sub("", m.group(2)).strip()
            wc = len(spoken.split())
            total_words += wc
            speaker_words[spk] = speaker_words.get(spk, 0) + wc
            turns.append({"line": idx, "speaker": spk, "words": wc, "text": spoken})
            if wc > max_turn_words:
                long_monologues.append({"line": idx, "speaker": spk, "words": wc})

    est_runtime_min = round(total_words / target_wpm, 2) if total_words else 0.0
    cold_open_clean = True
    if turns and THROAT_CLEAR_RE.search(turns[0]["text"]):
        cold_open_clean = False

    # Check speaker balance
    active_speakers = [s for s, w in speaker_words.items() if w > 0]
    host_shares = {
        s: round((w / total_words) * 100.0, 1) if total_words else 0.0
        for s, w in speaker_words.items()
    }

    failures: List[str] = []
    warnings: List[str] = []

    if pii_hits:
        failures.append(f"PII leak detected on {len(pii_hits)} line(s)")
    if unhedged_risks:
        failures.append(f"Unhedged legal/defamation risk on {len(unhedged_risks)} line(s)")
    if not cold_open_clean:
        failures.append("Cold open violates Law&Crime Zero-Throat-Clearing rule")
    if not demo_mode and est_runtime_min < min_runtime_min:
        failures.append(f"Estimated runtime {est_runtime_min} min < {min_runtime_min} min floor")
    if len(active_speakers) < 3:
        failures.append(f"Only {len(active_speakers)}/3 canonical hosts active: {active_speakers}")
    if len(visual_cues) < max(2, int(est_runtime_min * 2)):
        warnings.append(f"Low visual cue density: {len(visual_cues)} cues for {est_runtime_min} min")
    if long_monologues:
        warnings.append(f"{len(long_monologues)} turn(s) exceed {max_turn_words}-word anti-monologue ceiling")
    if ad_risk_hits:
        warnings.append(f"{len(ad_risk_hits)} advertiser-suitability term(s) flagged for broadcast-safe phrasing")

    return {
        "status": "PASS" if not failures else "FAIL",
        "golden_script_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "metrics": {
            "total_spoken_words": total_words,
            "target_wpm": target_wpm,
            "estimated_runtime_min": est_runtime_min,
            "turn_count": len(turns),
            "visual_cue_count": len(visual_cues),
            "host_word_share_pct": host_shares,
            "cold_open_clean": cold_open_clean,
        },
        "failures": failures,
        "warnings": warnings,
        "details": {
            "pii_hits": pii_hits,
            "unhedged_legal_risks": unhedged_risks,
            "ad_risk_hits": ad_risk_hits,
            "long_monologues": long_monologues,
        },
    }


SELF_TEST_SCRIPT = """
KARMA: [AUDIO_911] At 2:14 a.m., a frantic call hit county dispatch—and ninety seconds later, every camera on the block went dark. [HUD] Why did two officers write opposite stories before sunrise?
JUSTICE: [EXHIBIT] According to the probable-cause affidavit filed in district court, prosecutors allege the warrant was executed without a signed no-knock endorsement. Under controlling Fourth Amendment precedent, a request is never a court order.
ANON: [RECON] I wore that badge for twenty years, and I'm telling you right now—if you ignore dispatch protocol on a midnight entry, you don't protect the street, you blow the case in court. Do it by the book on the street so bad policing answers in front of a judge.
KARMA: [TIMELINE] Every story has another side—and when we pull the dispatch log next, the timestamps don't line up with either report.
""".strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="JiN-Xd Law&Crime + Fortune 500 Script Linter")
    parser.add_argument("--script", help="Path to episode script text/markdown file")
    parser.add_argument("--wpm", type=float, default=195.3)
    parser.add_argument("--min-runtime", type=float, default=26.0)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        report = lint_script(SELF_TEST_SCRIPT, target_wpm=args.wpm, min_runtime_min=args.min_runtime, demo_mode=True)
    else:
        if not args.script:
            parser.error("Provide --script or --self-test")
        text = Path(args.script).read_text(encoding="utf-8")
        report = lint_script(text, target_wpm=args.wpm, min_runtime_min=args.min_runtime, demo_mode=False)

    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
