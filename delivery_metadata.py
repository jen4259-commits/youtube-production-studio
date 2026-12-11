"""Reviewable case-specific metadata from the existing source ledger."""
from __future__ import annotations
import re
from urllib.parse import urlsplit

def _public_url(value):
    p=urlsplit(str(value or ""))
    return p.scheme=="https" and bool(p.hostname) and not p.username and not p.password

def build_metadata(project, *, short=False, chapter_package=None):
    info=project.case_info
    case=str(info.get("episode_name") or info.get("case_name") or project.name).strip()
    clean=lambda x: str(x).replace("<","(").replace(">",")").strip()
    title=clean(case + " | JiN-Xd Productions" + (" #Shorts" if short else ""))[:100]
    lines=[clean(case),"JiN-Xd Productions | Documentary and public-records analysis.",
           "Viewer discretion advised."]
    # Never copy unverified outcome, contradiction or allegation fields.
    sources=list(dict.fromkeys(s["url"] for s in project.sources
                if s.get("verified") is True and _public_url(s.get("url"))))
    if chapter_package is None and not short and hasattr(project, "root"):
        from youtube_chapters import verified_chapters
        master = project.root / "output" / "final_video.mp4"
        if master.is_file() and (master.parent / "render_receipt.json").is_file():
            chapter_package = verified_chapters(project)
    chapter_block = (chapter_package or {}).get("description_chapters", "") if not short else ""
    if chapter_block:
        lines.extend(["", chapter_block])
    if sources:
        lines.extend(["","Reviewed sources:",*sources[:15]])
    for label,key in (("Case tracker","public_tracker_url"),("Official store","public_store_url")):
        if _public_url(info.get(key)):
            lines.append(label+": "+info[key])
    lines.extend(["","Subscribe and tell us which case from the archives you want next.",
                  "For information and commentary, not legal advice.",
                  "#JiNXdProductions #Documentary"+(" #Shorts" if short else "")])
    tags=list(dict.fromkeys(["JiN-Xd Productions","Jinxed Productions","documentary","public records",
                            *re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]{3,}",case)]))[:20]
    tags=[t[:50] for t in tags]
    while sum(len(t)+3 for t in tags)>450:
        tags.pop()
    return {"title":title,"description":clean("\n".join(lines))[:4950],
            "tags":tags,"categoryId":"25","reviewed":False,
            **({"pinned_comment_draft":chapter_package["pinned_comment_draft"],
                "chapter_master_sha256":chapter_package["master_sha256"]} if chapter_block else {})}
