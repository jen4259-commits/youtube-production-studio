"""Private editorial inserts. A scene packet is not proof of factual accuracy."""
from __future__ import annotations
import json, math
from pathlib import Path

SECTIONS = {"case_intro", "affected_person", "defense_perspective", "legal_analysis",
            "law_enforcement_perspective", "public_questions", "competing_perspectives",
            "evidence_analysis", "case_outcome", "trio_recap"}
KINDS = {"synced_host", "document_explanation", "licensed_stock_illustration", "labeled_reconstruction"}

def read_packet(path, *, case_info, sources, evidence_count, root, probe, local_hash):
    if path is None:
        return {}
    root = Path(root).resolve(strict=True)
    path = Path(path).resolve(strict=True)
    if not path.is_relative_to(root) or path.stat().st_size > 2_000_000:
        raise ValueError("Expected local scene packet in production library.")
    packet = json.loads(path.read_text(encoding="utf-8"))
    if packet.get("private_only") is not True or packet.get("publication_approved") is not False:
        raise ValueError("Expected private review packet.")
    for k in ("episode", "case_name"):
        if not case_info.get(k) or packet.get(k) != case_info[k]:
            raise ValueError("Scene packet case identity mismatch.")
    known = {str(s.get("url", "")) for s in sources if s.get("url")}
    groups = {}
    seen = set()
    for row in packet.get("inserts", []):
        if row.get("section") not in SECTIONS or row.get("kind") not in KINDS:
            raise ValueError("Unknown scene category.")
        before = row.get("before_cut")
        if type(before) is not int or not 0 <= before <= evidence_count:
            raise ValueError("Invalid cut boundary.")
        urls = row.get("source_urls")
        if not isinstance(urls, list) or not urls or not all(isinstance(u, str) and u in known for u in urls):
            raise ValueError("Scene requires matching case source references.")
        if row.get("editorial_review_required") is not True:
            raise ValueError("Scene must retain editorial review status.")
        media = Path(row["path"]).resolve(strict=True)
        if not media.is_relative_to(root) or media.suffix.lower() not in {".mp4",".mov",".mkv",".m4v"}:
            raise ValueError("Scene must reference local production video.")
        h = local_hash(media)
        if h != row.get("sha256") or h in seen:
            raise ValueError("Changed or repeated scene asset.")
        seen.add(h)
        info = probe(media)
        d = float(row.get("duration",0))
        if not math.isfinite(d) or not 0 < d <= float(info["duration"])+.001 or not info.get("has_audio"):
            raise ValueError("Scene must be a bounded finished audio/video insert.")
        label = {"document_explanation":"DOCUMENT EXPLANATION",
                 "licensed_stock_illustration":"ILLUSTRATION - NOT ACTUAL FOOTAGE",
                 "labeled_reconstruction":"RECONSTRUCTION - NOT ACTUAL FOOTAGE"}.get(row["kind"],"")
        if row["kind"] != "synced_host" and row.get("visual_label") != label:
            raise ValueError("Illustrative inserts require their correct visible label.")
        cues = row.get("cues", [])
        if not isinstance(cues,list) or not cues:
            raise ValueError("Finished insert requires actual synchronized caption cues.")
        last = 0.
        for cue in cues:
            a,b=float(cue["start"]),float(cue["end"])
            if not math.isfinite(a+b) or not 0 <= a < b <= d+.001 or a < last-.001 or not str(cue["text"]).strip():
                raise ValueError("Invalid insert caption timing.")
            last=b
        groups.setdefault(before,[]).append({**row,"path":str(media),"duration":d,"sha256":h,"label":label})
    return groups
