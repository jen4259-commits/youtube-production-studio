"""Stable command interface for CrUsH-3d Studio and the original Swift launcher."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("preflight");p.add_argument("--library")
    sub.add_parser("identity", help="Show CrUsH-3d brand identity and legacy compatibility")
    p=sub.add_parser("assignment", help="Inspect or start a fresh private episode assignment");p.add_argument("episode");p.add_argument("--case");p.add_argument("--start",action="store_true");p.add_argument("--plan-only",action="store_true")
    p=sub.add_parser("capture-idea", help="Capture a private typed or dictated creative idea");p.add_argument("--show",default="");p.add_argument("--text")
    p=sub.add_parser("list-ideas", help="List recent local creative ideas");p.add_argument("--limit",type=int,default=20)
    sub.add_parser("capabilities", help="Probe local tools and synthetic FFmpeg pipelines")
    p=sub.add_parser("studio-acceptance",help="Check the current Mac checkout, runtime and native launcher sources");p.add_argument("--tests",action="store_true");p.add_argument("--native-source",type=Path)
    p=sub.add_parser("media-qc", help="Decode and measure a master without modifying it");p.add_argument("video");p.add_argument("--expected-seconds",type=float,required=True);p.add_argument("--notice-seconds",type=float,default=6)
    p=sub.add_parser("status");p.add_argument("project")
    p=sub.add_parser("tracker");p.add_argument("--output",required=True);p.add_argument("projects",nargs="+")
    p=sub.add_parser("sync-private-tracker");p.add_argument("snapshot")
    p=sub.add_parser("short-private");p.add_argument("project");p.add_argument("package");p.add_argument("approval");p.add_argument("--channel",required=True)
    p=sub.add_parser("build-private");p.add_argument("project")
    args=parser.parse_args()
    if args.command=="preflight":
        from diamond_preflight import audit
        result=audit(args.library)
    elif args.command=="assignment":
        from crushd_assignments import resolve,start
        from jinxd_production import default_library_root
        try:
            result=resolve(args.episode,default_library_root())
            if args.start:
                raise SystemExit(start(result,args.case,args.plan_only))
            if args.plan_only or args.case:parser.error("--case and --plan-only require --start")
        except ValueError as exc:parser.error(str(exc))
    elif args.command=="capture-idea":
        from crushd_idea_vault import capture
        note=args.text if args.text is not None else input("Dictate or type your idea, then press Return: ")
        result=capture(note,args.show)
    elif args.command=="list-ideas":
        from crushd_idea_vault import recent
        result=recent(args.limit)
    elif args.command=="identity":
        from crushd_brand import identity
        result=identity()
    elif args.command=="studio-acceptance":
        from crushd_studio_acceptance import audit,NATIVE
        result=audit(args.native_source or NATIVE,args.tests)
    elif args.command=="capabilities":
        from diamond_capability_audit import audit
        result=audit()
    elif args.command=="media-qc":
        from production_validation import inspect_master
        result=inspect_master(args.video,args.expected_seconds,notice_seconds=args.notice_seconds)
    elif args.command=="status":
        from delivery_status import status
        from project_manager import Project
        result=status(Project.load(args.project))
    elif args.command=="tracker":
        from tracker_projection import private_snapshot,write_new
        from project_manager import Project
        data=private_snapshot([Project.load(x) for x in args.projects])
        write_new(args.output,data)
        result={"status":"local_snapshot_created","path":args.output}
    elif args.command=="sync-private-tracker":
        from tracker_sync import sync_private_status,MASTER_TRACKER_ID
        from drive_archive import _drive_service
        from googleapiclient.discovery import build
        data=json.loads(Path(args.snapshot).read_text())
        drive=_drive_service(Path.cwd())
        sheets=build("sheets","v4",http=drive._http,cache_discovery=False)
        result=sync_private_status(sheets,drive,data,MASTER_TRACKER_ID)
    elif args.command=="short-private":
        from delivery_auth import get_delivery_service
        from youtube_delivery import deliver_private_short
        from project_manager import Project
        approval=json.loads(Path(args.approval).read_text())
        result=deliver_private_short(Project.load(args.project),get_delivery_service(),args.channel,args.package,approval)
    else:
        import sys
        from legacy_production_bridge import build
        result=build(args.project,progress=lambda msg:print(msg,file=sys.stderr,flush=True))
    print(json.dumps(result,indent=2,ensure_ascii=False,default=str))

if __name__=="__main__":
    main()
