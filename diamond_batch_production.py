"""One isolated private production acceptance pass. No paid services or publishing."""
from __future__ import annotations
import argparse
import fcntl
import json
import shutil
from pathlib import Path
from uuid import uuid4
from datetime import datetime,timezone

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case",default="Karen Garner")
    parser.add_argument("--episode",default="EP-01")
    parser.add_argument("--new-case",action="store_true",help="Allocate a private uncatalogued episode ID beyond the reserved 1–200 catalog.")
    parser.add_argument("--request-id",default="")
    parser.add_argument("--resume",type=Path,help="Resume an existing private batch workspace, preserving its transcript cache.")
    parser.add_argument("--resume-acquisition",type=Path,help="Reuse a prior fresh build acquisition report in its own workspace.")
    parser.add_argument("--polish",action="store_true",help="Make a new private editorial review while preserving the previous render.")
    parser.add_argument("--plan-only",action="store_true",help="Recover and validate source-first cut candidates without generating voices or rendering.")
    parser.add_argument("--writer-draft",type=Path,help="Import a source-linked external draft in the private workspace; editorial review remains mandatory.")
    parser.add_argument("--redraft",action="store_true",help="Replace the flawed private script with a fresh evidence-bound draft; preserve prior project and renders.")
    parser.add_argument("--roundtable",type=Path,help="Producer-selected existing rotating roundtable video.")
    parser.add_argument("--allow-new-media",action="store_true",help="Explicitly allow bounded public media discovery if local footage is absent.")
    parser.add_argument("--fresh-assignment",action="store_true",help="Start a new private assignment with current public-source discovery, even if local media exists.")
    parser.add_argument("--character-spec",type=Path,help="Run isolated MPFB character prototype batch instead of episode production.")
    parser.add_argument("--character-receipts",type=Path)
    args=parser.parse_args()
    if args.character_spec:
        if not args.character_receipts: parser.error("Character receipts path required")
        import subprocess
        python=Path.home()/"Library/Application Support/JiN-Xd/Upstream/mpfb-mcp/.venv/bin/python"
        with (Path.home()/".jinxd-character-batch.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            subprocess.run([str(python),str(Path(__file__).parent/"tools/mpfb_character_batch.py"),str(args.character_spec),str(args.character_receipts)],check=True)
        return
    if args.character_receipts: parser.error("Character spec required")
    if args.new_case:
        if args.resume or args.polish or args.redraft or args.resume_acquisition:parser.error("New case must start a fresh workspace.")
        args.fresh_assignment=True
    if args.fresh_assignment and (args.resume or args.polish or args.redraft or args.roundtable):parser.error("Fresh assignments require a new workspace; use the existing edit mode for resumes.")
    if args.resume_acquisition and (not args.resume or args.polish or args.plan_only or not args.allow_new_media):parser.error("Resume acquisition requires the original fresh private workspace and --allow-new-media.")
    if args.fresh_assignment:args.allow_new_media=True
    if args.polish and (not args.resume or args.allow_new_media):parser.error("Polish requires an existing local private batch; no new media.")
    if args.redraft and not (args.polish or args.resume_acquisition):parser.error("Redraft requires --polish or a verified prior acquisition report.")
    if args.writer_draft and not (args.resume and args.resume_acquisition and args.redraft):parser.error("External writer draft requires resume, resume-acquisition and redraft.")
    if args.roundtable and not args.polish:parser.error("Select the roundtable during a private polish pass.")
    subject=args.case.strip()
    if not subject or len(subject)>250 or "\n" in subject:parser.error("Enter a specific case title.")
    if args.request_id and not args.request_id.isdigit():parser.error("Numeric MuckRock request ID required.")
    from diamond_preflight import audit
    from jinxd_production import default_library_root
    from tracker_projection import write_new
    from project_manager import Project
    from legacy_production_bridge import build
    from diamond_local_acceptance import assess
    from diamond_case_inputs import recovery_inputs
    root=Path.home()/"JiNXd_Diamond_Diagnostics"/"Launcher"/"reports"
    root.mkdir(parents=True,exist_ok=True)
    library=default_library_root().resolve()
    with (root/"studio_job.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit("A Diamond job is active. No duplicate job started.")
        if args.new_case:
            from diamond_case_inputs import normalized
            used=set(range(1,201))
            for manifest in (root/"workspaces").glob("case_batch_*/project.json"):
                try:
                    info=json.loads(manifest.read_text()).get("case_info",{})
                    if normalized(info.get("case_name",""))==normalized(subject):
                        raise SystemExit("Matching private case already exists: "+str(info.get("episode"))+". Use its existing workspace; no duplicate started.")
                    ep=str(info.get("episode",""))
                    if ep.startswith("EP-") and ep[3:].isdigit():used.add(int(ep[3:]))
                except (OSError,ValueError,TypeError):continue
            args.episode="EP-"+str(max(used)+1)
            print("New private case assignment: "+args.episode+" — "+subject,flush=True)
        result={"case":subject,"episode":args.episode,"checked_at":datetime.now(timezone.utc).isoformat(),
                "publication_approved":False,"paid_services":False,"new_media_allowed":args.allow_new_media,"fresh_assignment":args.fresh_assignment}
        report=root/("batch_"+uuid4().hex[:12]+".json")
        local=audit(str(library))
        result["preflight_passed"]=local.get("local_preflight_passed",False)
        result["free_gb"]=round(shutil.disk_usage(root).free/1e9,2)
        # Verify the already downloaded evidence without re-downloading it.
        recovered,media,issues=recovery_inputs(root,subject,args.request_id)
        result["recovery_handoff"]={"matching_documents":len(recovered),"candidate_videos":len(media),"issues":issues}
        print("Recovered selected-case document candidates: "+str(len(recovered)),flush=True)
        reserve_ok=shutil.disk_usage(root).free>=15_000_000_000
        if not result["preflight_passed"] or not reserve_ok:
            blockers=list(local.get("blockers",[]))
            if not reserve_ok:blockers.append("15 GB free reserve required before production.")
            result.update(status="blocked_preflight",blockers=blockers)
        else:
            if args.resume:
                path=args.resume.expanduser().resolve()
                if path.parent!=(root/"workspaces").resolve() or not path.name.startswith("case_batch_") or not (path/"project.json").is_file():
                    raise SystemExit("Resume requires an existing private batch workspace.")
                project=Project.load(str(path))
                info=project.case_info
                if info.get("case_name")!=subject or info.get("episode")!=args.episode or info.get("private_review_only") is not True or info.get("local_first_batch") is not True or info.get("publication_hold") is not True:
                    raise SystemExit("Resume workspace does not match the selected private case.")
                if info.get("latest_private_review") and not (args.polish or args.plan_only):
                    raise SystemExit("Existing private render preserved; choose a new workspace for further editing.")
                if bool(info.get("local_only"))==bool(args.allow_new_media) or str(info.get("recovery_request_id",""))!=args.request_id:
                    raise SystemExit("Resume settings differ from original private batch.")
                shutil.copy2(path/"project.json",path/("project_before_resume_"+uuid4().hex[:8]+".json"))
                if args.roundtable:
                    from diamond_dialogue_polish import register_roundtable
                    register_roundtable(project,args.roundtable)
                print("Resuming private workspace and existing transcripts: "+str(path),flush=True)
            else:
                path=root/"workspaces"/("case_batch_"+uuid4().hex[:12])
                path.mkdir(parents=True,exist_ok=False)
                project=Project(path.name,str(path),target_duration=1800)
                project.case_info.update(case_name=subject,episode_name=subject,episode=args.episode,
                     catalog_episode_id="" if args.new_case else args.episode,recovery_request_id=args.request_id,
                     production_mode="deep",local_first_batch=True,local_only=not args.allow_new_media,
                     fresh_assignment=args.fresh_assignment,
                     automatic_build_requested=True,publication_hold=True,managed_newsroom=True,
                     private_review_only=True,captions_reviewed=False)
                project.save()
            from crushd_wardrobe import pin_for_episode
            wardrobe=pin_for_episode(project.case_info,args.episode)
            project.save()
            print("Wardrobe continuity: "+wardrobe["status"],flush=True)
            print("PRIVATE 30-MINUTE TARGET: "+str(path),flush=True)
            built=build(str(path),progress=lambda msg:print(msg,flush=True),polish=args.polish,redraft=args.redraft,plan_only=args.plan_only,resume_acquisition=args.resume_acquisition,writer_draft=args.writer_draft)
            technical=assess(built) and built.get("caption_validation",{}).get("status")=="parsed"
            result.update(status="technical_full_length_private_review" if technical else "production_incomplete_or_review_required",
                          technical_full_length_passed=technical,editorial_review_required=True,project=str(path),
                          engine_report=built.get("report_path"),engine_status=built.get("status"),
                          source_first_timeline=built.get("source_first_timeline"),planned_source_seconds=built.get("planned_source_seconds"),known_audio_source_seconds=built.get("known_audio_source_seconds"),
                          source_edit=built.get("source_edit"),
                          local_inputs=built.get("local_inputs"),output=built.get("output"),
                          duration_seconds=(built.get("measured_media") or {}).get("duration"),
                          captions=built.get("caption_validation"),render_validation=built.get("render_validation"),
                          omitted_scene_ids=built.get("omitted_scene_ids",[]),errors=built.get("errors",[]))
        write_new(report,result)
        print(json.dumps(result,indent=2,default=str),flush=True)
        print("BATCH REPORT: "+str(report),flush=True)
        if result["status"]!="technical_full_length_private_review" and not (args.plan_only and result.get("engine_status") in {"source_plan_ready_for_review","source_catalog_ready_for_review"}):raise SystemExit(2)

if __name__=="__main__":main()
