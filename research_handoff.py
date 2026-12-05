"""Durable local research handoff; never replace a project's edits implicitly."""
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
from uuid import uuid4

from source_research import EpisodeResearchResult, ResearchReport, ResearchSource

def preserve_result(project_root, result):
    root = Path(project_root).resolve()
    if not (root / "project.json").is_file():
        raise ValueError("Cannot locate original research project.")
    folder = root / "research_results"
    folder.mkdir(exist_ok=True)
    path = folder / (datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid4().hex[:8] + ".json")
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"project_root": str(root), "report": asdict(result.report),
                                     "scenes": result.scenes}, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)
    return path

def load_result(path, project_root):
    root = Path(project_root).resolve()
    path = Path(path).resolve()
    if path.parent != root / "research_results":
        raise ValueError("Select a saved result belonging to this project.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if Path(data["project_root"]).resolve() != root:
        raise ValueError("Saved research belongs to a different project.")
    report = data["report"]
    report["sources"] = [ResearchSource(**s) for s in report["sources"]]
    return EpisodeResearchResult(report=ResearchReport(**report), scenes=data["scenes"])
