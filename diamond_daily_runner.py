"""Upgrade only the daily backend; reuse installed launcher and existing daily lock."""
from __future__ import annotations
import argparse
import asyncio
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
from uuid import uuid4

LABEL="com.jinxd.studio.diamond.daily"

def daily_radar(args, report_write):
    from diamond_trend_feed import fetch, matches, FEED
    from editorial_radar import scan, DEFAULT_KEYWORDS
    from source_research import SourceResearchEngine
    from research import OllamaClient
    terms,issue=fetch()
    print("Google Search US trends: "+(issue or str(len(terms))+" fresh legal terms"),flush=True)
    keywords=list(dict.fromkeys([r["term"] for r in terms[:3]]+list(DEFAULT_KEYWORDS)))[:6]
    with SourceResearchEngine(cache_path=args.output/"radar_cache.sqlite3") as engine:
        candidates,errors=asyncio.run(scan(engine,OllamaClient(),keywords,""))
    result=[]
    for c in candidates[:3]:
        matched=matches(c["title"],terms)
        result.append({"title":c["title"],"score":c["score"],"sourceCount":c["source_count"],
          "sources":c["source_urls"],"relationshipReview":bool(c.get("incident_relationship_review_required")),
          "trendTerms":[m["term"] for m in matched],"tags":list(dict.fromkeys([c["title"]]+[m["term"] for m in matched])),
          "videoLeads":c.get("video_leads",[])})
    result.sort(key=lambda c:(not bool(c["trendTerms"]),not bool(c["videoLeads"]),-c["score"]))
    for i,c in enumerate(result,1):c["rank"]=i
    data={"status":"research candidates" if result else "No supported candidates","candidates":result,
          "trends":terms,"trendError":issue,"providerErrors":errors,"ranking":"Google Search term overlap, returned video leads and evidence score; not YouTube demand.",
          "googleFeed":FEED,"retrievedAt":datetime.now(timezone.utc).isoformat(),"publicationApproved":False}
    data["reportPath"]=report_write(args.output,data,"radar")
    return data

def gate_for_build(data):
    # Keep all research visible, but do not spend a daily build on absent media leads.
    return {**data,"candidates":[c for c in data["candidates"] if c.get("videoLeads")]}

def install():
    path=Path.home()/"Library"/"LaunchAgents"/(LABEL+".plist")
    original=path.read_bytes()
    cfg=plistlib.loads(original)
    argv=cfg.get("ProgramArguments",[])
    if cfg.get("Label")!=LABEL or len(argv)<3:
        raise SystemExit("Unexpected existing LaunchAgent; no changes made.")
    if Path(argv[2]).name=="diamond_daily_runner.py":
        print("Daily runner already configured.");return
    resources=Path(argv[2]).resolve().parent
    expected=Path.home()/"JiNXd_Diamond_Diagnostics"/"Launcher"
    if Path(argv[2]).name!="studio_actions.py" or not resources.is_relative_to(expected.resolve()):
        raise SystemExit("Unknown launcher resources; schedule retained unchanged.")
    if not all((resources/x).is_file() for x in ("autopilot.py","studio_actions.py")):
        raise SystemExit("Installed launcher resources missing.")
    config=json.loads((resources/"launcher_config.json").read_text())
    if Path(config["checkout"]).resolve()!=Path(__file__).resolve().parent:
        raise SystemExit("LaunchAgent uses a different checkout; no changes made.")
    output=Path(config["output"])
    output.mkdir(parents=True,exist_ok=True)
    with (output/"studio_job.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit("A studio job is active. Schedule unchanged.")
        domain="gui/"+str(os.getuid())
        service=domain+"/"+LABEL
        if subprocess.run(["/bin/launchctl","print",service],capture_output=True).returncode:
            raise SystemExit("Existing schedule is not loaded. Inspect before changing.")
        backup=path.with_name(path.name+".backup-"+uuid4().hex[:8])
        with backup.open("xb") as f:f.write(original)
        cfg["ProgramArguments"]=[argv[0],argv[1],str(Path(__file__).resolve()),"--resources",str(resources)]
        tmp=path.with_name(path.name+".pending-"+uuid4().hex[:8])
        with tmp.open("xb") as f:plistlib.dump(cfg,f)
        subprocess.run(["/bin/launchctl","bootout",service],check=True)
        try:
            tmp.replace(path)
            subprocess.run(["/bin/launchctl","bootstrap",domain,str(path)],check=True)
            subprocess.run(["/bin/launchctl","print",service],check=True,stdout=subprocess.DEVNULL)
        except Exception:
            subprocess.run(["/bin/launchctl","bootout",service],capture_output=True)
            path.write_bytes(original)
            subprocess.run(["/bin/launchctl","bootstrap",domain,str(path)],check=False)
            raise
        print("Daily schedule upgraded in place. Existing cadence preserved. Backup: "+str(backup))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--install",action="store_true")
    p.add_argument("--resources",type=Path)
    p.add_argument("--scan-only",action="store_true")
    args=p.parse_args()
    if args.install:return install()
    if not args.resources:raise SystemExit("Supply installed launcher resources.")
    resources=args.resources.resolve(strict=True)
    cfg=json.loads((resources/"launcher_config.json").read_text())
    sys.path.insert(0,str(resources))
    from studio_actions import build, report_write
    from autopilot import run
    from types import SimpleNamespace
    job=SimpleNamespace(output=Path(cfg["output"]),library=Path(cfg["library"]))
    job.output.mkdir(parents=True,exist_ok=True)
    with (job.output/"studio_job.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit("Another Diamond job is active.")
        if args.scan_only:
            result=daily_radar(job,report_write)
        else:
            # The original daily runner still owns once-per-day and storage checks.
            result=run(job,lambda _:gate_for_build(daily_radar(job,report_write)),build)
        print("JINXD_RESULT "+json.dumps(result,ensure_ascii=False,default=str),flush=True)

if __name__=="__main__":main()
