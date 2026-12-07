"""Local private acceptance run. Never promotes, publishes, installs or spends credits."""
from __future__ import annotations
import argparse
import asyncio
import fcntl
import json
import os
from pathlib import Path
import shutil
from datetime import datetime, timezone
from uuid import uuid4
from urllib.parse import urlsplit

def assess(report, target=1800):
    media=report.get("measured_media") or {}
    validation=report.get("render_validation") or {}
    omitted=report.get("omitted_scene_ids") or []
    # Source-first reviews need actual sampled caption visibility and no missing visuals.
    state=report.get("status")
    acceptable=(state=="private_review_rendered" or (
        state=="source_first_private_review_rendered"
        and report.get("caption_visibility",{}).get("status")=="sampled_visible"
        and report.get("pending_host_visuals")==0
        and not report.get("voiceover_visual_gaps")
    ))
    # Do not promote a research cut. This checks technical completion only.
    return (acceptable
            and float(media.get("duration",0)) >= target-1
            and not omitted and validation.get("status")=="decoded"
            and bool(validation.get("sha256")) and not validation.get("warnings")
            and bool(report.get("output")) and Path(report["output"]).is_file())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case",default="")
    p.add_argument("--seed",action="append",default=[],help="Exact public case-record URL; repeat for distinct publishers.")
    p.add_argument("--library",type=Path,default=Path.home()/"Desktop"/"JiN-Xd_Production_Library")
    p.add_argument("--output",type=Path,default=Path.home()/"JiNXd_Diamond_Diagnostics"/"Launcher"/"reports")
    args=p.parse_args()
    from diamond_preflight import audit
    from diamond_trend_feed import fetch
    from research import MuckRockClient, DocumentCloudClient
    from tracker_projection import write_new
    args.output.mkdir(parents=True,exist_ok=True)
    with (args.output/"studio_job.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit("Another Diamond job is active. No second job started.")
        local=audit(str(args.library))
        free=shutil.disk_usage(args.output).free
        terms,issue=fetch()
        providers={}
        subject=args.case.strip() or "Karen Garner arrest"
        for label,client in (("MuckRock",MuckRockClient()),("DocumentCloud",DocumentCloudClient())):
            try:
                results=client.search(subject,rows=2)
                providers[label]={"status":"response_received","lead_count":len(results)}
            except Exception as exc:
                providers[label]={"status":"unavailable","error":str(exc)[:250]}
        state={"checked_at":datetime.now(timezone.utc).isoformat(),"preflight":local,
               "free_bytes":free,"trends":terms,"trend_error":issue,"providers":providers,
               "publication_approved":False}
        report_path=args.output/("acceptance_"+uuid4().hex[:12]+".json")
        write_new(report_path,state)
        print(json.dumps(state,indent=2,default=str),flush=True)
        print("DIAGNOSTIC REPORT: "+str(report_path),flush=True)
        if not args.case:return
        if not local.get("local_preflight_passed") or free<15_000_000_000:
            raise SystemExit("Documentary test blocked: local preflight or 15 GB free-space reserve. No render started.")
        if not subject or len(subject)>250 or "\n" in subject:
            raise SystemExit("Provide one exact case title.")
        from project_manager import Project
        from source_research import SourceResearchEngine
        from evidence_discovery import search_evidence
        from legacy_production_bridge import relevant_title, build
        from research import OllamaClient
        from staged_documentary import draft_sections
        root=args.output/"workspaces"/("case_full_"+uuid4().hex[:12])
        root.mkdir(parents=True,exist_ok=False)
        project=Project(root.name,str(root),target_duration=1800)
        project.case_info.update(case_name=subject,episode_name=subject,production_mode="deep",
             automatic_build_requested=True,publication_hold=True,managed_newsroom=True,
             private_review_only=True,captions_reviewed=False)
        project.save()
        print("PRIVATE FULL TEST: "+str(root),flush=True)
        from source_research import ResearchReport, ResearchSource
        import re
        with SourceResearchEngine(cache_path=root/"research_cache.sqlite3") as engine:
            if args.seed:
                # Direct case-specific seeds avoid recent-news bias for archive episodes.
                result=ResearchReport(subject)
                unique=list(dict.fromkeys(args.seed))[:10]
                print("Fetching explicit historical case records",flush=True)
                fetched=asyncio.run(engine.fetch_many(unique))
                for item in fetched:
                    if isinstance(item,dict):
                        result.provider_errors[item.get("url","seed")]=item.get("error","Unavailable")
                        continue
                    if not isinstance(item,ResearchSource):continue
                    # Explicit leads still need matching retrieved text.
                    title=item.metadata.get("title") or item.title
                    item.title=title
                    named=re.sub(r"\s+"," ",item.content.casefold())
                    key=re.sub(r"\s+"," ",subject.casefold()).strip()
                    if not (relevant_title(subject,title) or key in named):
                        result.provider_errors[item.url]="Retrieved text/title did not establish the selected case."
                        continue
                    if title==item.url:
                        item.title=subject+" — "+(urlsplit(item.url).hostname or "public record")
                    item.publisher=item.publisher or (urlsplit(item.url).hostname or "")
                    result.sources.append(item)
                sources=[s for s in result.sources if s.content.strip()]
            else:
                result=asyncio.run(search_evidence(engine,subject,expanded=True,rows=3,progress=print))
                sources=[s for s in result.sources if s.content.strip() and relevant_title(subject,s.title)]
        print("Matched retrieved records: "+str(len(sources)),flush=True)
        for source in sources:print("  "+source.title+" · "+source.url,flush=True)
        for url,error in result.provider_errors.items():print("Source issue: "+str(url)+" · "+str(error)[:240],flush=True)
        if len({urlsplit(s.url).hostname for s in sources})<2:
            write_new(root/"acceptance_result.json",{"status":"insufficient_case_sources","publication_approved":False,
                      "provider_errors":result.provider_errors})
            raise SystemExit("Not enough distinct case-matched sources for a full documentary draft.")
        ids={}
        for s in sources[:10]:
            row=project.add_source(title=s.title,url=s.url,publisher=s.publisher,
                   source_type=s.source_type,notes="Candidate source; incident and rights review required.")
            row["media_candidates"]=s.metadata.get("media_candidates",[])
            ids[s.url]=row["id"]
        scenes,gaps=draft_sections(OllamaClient(),project,
            "Draft a source-bound investigative documentary about this one incident only. "
            "Use original approved hosts, no invented facts or filler. Target 30 minutes including evidence.",
            sources[:10],progress=print)
        for row in scenes:
            links=row.get("source_urls",[])
            if not links or any(url not in ids for url in links):continue
            project.add_scene(title=row["title"],duration=row["duration"],dialogue=row["dialogue"],
                source_ids=[ids[url] for url in links],cue=row.get("cue",""),notes=row.get("notes",""),
                section_type=row["section_type"])
        project.save()
        write_new(root/"draft_acceptance.json",{"gaps":gaps,"provider_errors":result.provider_errors,
                  "scenes":len(project.scenes),"target_seconds":1800,"private_only":True})
        if not project.scenes:raise SystemExit("No source-bound scenes available.")
        if shutil.disk_usage(root).free<15_000_000_000:raise SystemExit("Storage reserve reached before acquisition.")
        report=build(str(root),progress=lambda msg:print(msg,flush=True))
        passed=assess(report)
        result={"status":"technical_full_length_private_review" if passed else "incomplete_full_documentary_test",
                "technical_target_passed":passed,"editorial_review_required":True,"publication_approved":False,
                "engine_report":report.get("report_path"),"output":report.get("output"),
                "engine_status":report.get("status"),"errors":report.get("errors",[])}
        write_new(root/"acceptance_result.json",result)
        print(json.dumps(result,indent=2),flush=True)
        if not passed:raise SystemExit(2)

if __name__=="__main__":main()
