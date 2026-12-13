#!/opt/homebrew/bin/python3
"""
04_true_crime_research_osint.py — Public Court Dockets, FOIA Drafter & Timeline Matrix ($0.00 Local)
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
import urllib.parse
import urllib.request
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


class TrueCrimeResearchOSINT:
    """Queries open legal archives, drafts FOIA letters, and builds contradiction matrices."""

    def __init__(self, router: CloudStorageRouter) -> None:
        self.research_dir = router.subdir("01_SCRIPTS_AND_BIBLE")

    def search_courtlistener_dockets(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        url = f"https://www.courtlistener.com/api/rest/v3/search/?q={urllib.parse.quote(query)}&type=o"
        req = urllib.request.Request(url, headers={"User-Agent": "JiNXdResearchDesk/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return [
                    {
                        "case_name": r.get("caseName", "Unknown"),
                        "docket": r.get("docketNumber", "N/A"),
                        "court": r.get("court", "Unknown"),
                        "date_filed": r.get("dateFiled", "Unknown"),
                        "url": f"https://www.courtlistener.com{r.get('absolute_url', '')}",
                    }
                    for r in data.get("results", [])[:limit]
                ]
        except Exception as err:
            return [{"status": "offline_local_mode", "detail": str(err)}]

    def draft_foia_request(self, agency: str, incident_summary: str) -> str:
        return (
            f"Date: {datetime.now().strftime('%B %d, %Y')}\n"
            f"To: Public Records Custodian, {agency}\n"
            f"Subject: Public Records / FOIA Request — {incident_summary[:80]}\n\n"
            f"Pursuant to applicable Freedom of Information laws, please provide electronic copies of:\n"
            f"1. Computer-Aided Dispatch (CAD) logs and 911 audio recordings.\n"
            f"2. Initial incident reports, supplemental narratives, and evidence chain-of-custody logs.\n"
            f"3. Body-worn camera and fixed security camera footage regarding: {incident_summary}.\n\n"
            f"Please waive fees as a news/documentary production or notify if fees exceed $25.00.\n\n"
            f"Sincerely,\nJiN-Xd Investigative Research Desk"
        )

    def build_contradiction_timeline(self, episode_slug: str, raw_text: str) -> Dict[str, Any]:
        times = re.findall(r"\b\d{1,2}:\d{2}\s*(?:AM|PM|am|pm)?\b", raw_text)
        prompt = (
            "Extract chronological events and flag any timestamp discrepancies from these notes. "
            "Output ONLY valid JSON with keys: events (list of strings), contradictions (list of strings).\n\n"
            f"Notes:\n{raw_text[:2200]}"
        )
        llm_raw = query_local_llm(prompt, max_tokens=500)
        match = re.search(r"\{.*\}", llm_raw, re.DOTALL)
        parsed_ai: Dict[str, Any] = {}
        if match:
            try:
                parsed_ai = json.loads(match.group(0))
            except json.JSONDecodeError:
                parsed_ai = {}

        matrix = {
            "episode_slug": episode_slug,
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "cost_usd": 0.0,
            "extracted_timestamps": times,
            "events": parsed_ai.get("events", [f"Timestamp detected: {t}" for t in times]),
            "contradictions": parsed_ai.get(
                "contradictions",
                ["Verify alignment between dispatch logs and camera timestamps."] if len(times) >= 2 else [],
            ),
        }
        out_path = self.research_dir / f"{episode_slug}_research_dossier.json"
        out_path.write_text(json.dumps(matrix, indent=2), encoding="utf-8")
        return {"dossier_path": str(out_path), "matrix": matrix}


if __name__ == "__main__":
    router = CloudStorageRouter()
    osint = TrueCrimeResearchOSINT(router)
    slug = safe_slug(sys.argv[1]) if len(sys.argv) > 1 else "jin_xd_s01e01"
    sample_notes = (
        "At 02:14 AM dispatch logged an emergency call three miles from the harbor. "
        "Security cameras at the dock gate recorded the vehicle entering at 02:02 AM."
    )
    foia_txt = osint.draft_foia_request("Metro Police Records Division", sample_notes)
    (router.subdir("01_SCRIPTS_AND_BIBLE") / f"{slug}_FOIA_request.txt").write_text(foia_txt, encoding="utf-8")
    res = osint.build_contradiction_timeline(slug, sample_notes)
    print(json.dumps(res, indent=2))
