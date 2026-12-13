#!/opt/homebrew/bin/python3
"""
06_legal_pio_accountability.py — E&O Clearance, Police PIO Desk & Public Accountability ($0.00 Local)
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

_spec = importlib.util.spec_from_file_location(
    "zero_cost_enforcer",
    Path(__file__).resolve().parent / "01_zero_cost_enforcer.py",
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
CloudStorageRouter = _mod.CloudStorageRouter
query_local_llm = _mod.query_local_llm
safe_slug = _mod.safe_slug


class LegalPIOAccountabilityDesk:
    """Handles E&O legal clearance, Police PIO outreach logs, and audience hard-question audits."""

    def __init__(self, router: CloudStorageRouter) -> None:
        self.legal_dir = router.subdir("09_LEGAL_AND_QA")

    def run_eo_clearance(self, episode_slug: str, script_text: str) -> Dict[str, Any]:
        risky_terms = ["guilty", "murderer", "fraudster", "stole", "bribed"]
        flags: List[Dict[str, Any]] = []
        for idx, line in enumerate(script_text.splitlines(), start=1):
            for term in risky_terms:
                if re.search(rf"\b{term}\b", line, re.IGNORECASE) and "alleged" not in line.lower():
                    flags.append({
                        "line": idx,
                        "term": term,
                        "fix": "Attribute directly to court filing or prefix with 'allegedly'.",
                    })

        report = {
            "episode_slug": episode_slug,
            "cost_usd": 0.0,
            "eo_cleared": len(flags) == 0,
            "flagged_items": flags,
            "mandatory_disclaimer": (
                "All individuals are presumed innocent until proven guilty in a court of law. "
                "Reconstructions are based on public court records and official dispatch logs."
            ),
            "audited_utc": datetime.now(timezone.utc).isoformat(),
        }
        out_path = self.legal_dir / f"{episode_slug}_EO_Clearance_Report.json"
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return {"report_path": str(out_path), "report": report}

    def log_police_pio_statement(
        self, episode_slug: str, agency: str, case_number: str, statement: str
    ) -> Dict[str, Any]:
        inquiry = (
            f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}\n"
            f"To: Public Information Officer, {agency}\n"
            f"Subject: Right-of-Reply Media Inquiry — Case #{case_number}\n\n"
            f"We are preparing an investigative broadcast report on Case #{case_number}. "
            f"Please confirm on the record whether {agency} stands by the timeline in your statement: "
            f"\"{statement[:180]}\" prior to broadcast.\n\n"
            f"Respectfully,\nJiN-Xd Investigative Standards Desk"
        )
        record = {
            "episode_slug": episode_slug,
            "agency": agency,
            "case_number": case_number,
            "fair_report_narration": f"In a written statement, {agency} said: \"{statement.strip()}\"",
            "right_of_reply_inquiry": inquiry,
        }
        out_path = self.legal_dir / f"{episode_slug}_PIO_Record.json"
        out_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        return {"pio_path": str(out_path), "record": record}

    def audit_hard_questions(
        self, episode_slug: str, public_comments: List[str], script_text: str
    ) -> Dict[str, Any]:
        questions = [c.strip() for c in public_comments if "?" in c][:5]
        audits: List[Dict[str, Any]] = []
        for rank, q in enumerate(questions, start=1):
            keywords = [w.lower() for w in re.findall(r"\b[a-zA-Z]{4,}\b", q)]
            answered = any(kw in script_text.lower() for kw in keywords)
            prompt = (
                f"Write one factual 18-word broadcast line ([CAM 2] [EXHIBIT A]) answering this viewer question "
                f"based on the script:\nQuestion: {q}\nScript:\n{script_text[:1200]}"
            )
            ai_beat = query_local_llm(prompt, max_tokens=90).strip()
            audits.append({
                "rank": rank,
                "public_question": q,
                "answered_in_script": answered,
                "follow_up_beat": ai_beat or f"[CAM 2] [EXHIBIT A] Viewers asked: {q} Here is what the official record shows.",
            })

        report = {
            "episode_slug": episode_slug,
            "cost_usd": 0.0,
            "questions_reviewed": len(questions),
            "hard_questions_audit": audits,
        }
        out_path = self.legal_dir / f"{episode_slug}_Public_Accountability.json"
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return {"accountability_path": str(out_path), "report": report}


if __name__ == "__main__":
    router = CloudStorageRouter()
    desk = LegalPIOAccountabilityDesk(router)
    slug = safe_slug(sys.argv[1]) if len(sys.argv) > 1 else "jin_xd_s01e01"
    sample_script = "KARMA: Dispatch logged the call at 02:14 AM, twelve minutes after the harbor gate camera."
    eo = desk.run_eo_clearance(slug, sample_script)
    pio = desk.log_police_pio_statement(slug, "Metro Police Department", "24-0918", "Officers responded promptly to the call.")
    acc = desk.audit_hard_questions(slug, ["Why was there a 12-minute gap in the dispatch log?"], sample_script)
    print(json.dumps({"eo": eo["report"], "pio": pio["record"]["agency"], "accountability": acc["report"]}, indent=2))
