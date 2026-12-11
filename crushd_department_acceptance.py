"""Single local acceptance batch. Private fixtures, real render checks, no publication."""
from __future__ import annotations
import argparse,fcntl,json,os,shutil,subprocess,sys,time
from pathlib import Path
from datetime import datetime,timezone
from uuid import uuid4

ROOT=Path(__file__).resolve().parent
REPORTS=Path.home()/"JiNXd_Diamond_Diagnostics/Launcher/reports"
SHARED=Path(os.environ.get("CRUSH3D_SHARED_ROOT",str(Path.home()/"Library/CloudStorage/GoogleDrive-jen4259@gmail.com/My Drive/CrUsH-3d")))
class Blocked(Exception):pass

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--episode",default="EP-02")
    ap.add_argument("--skip-voice",action="store_true")
    a=ap.parse_args()
    from crushd_voice_studio import private_workspace,read_json
    from crushd_production_standards import STANDARDS
    from crushd_assignments import normalize_episode
    from production_validation import validate_code,validate_render,inspect_loudness
    REPORTS.mkdir(parents=True,exist_ok=True)
    dest=REPORTS/"department_acceptance"/(datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+uuid4().hex[:8])
    dest.mkdir(parents=True)
    receipt={"checked_at":datetime.now(timezone.utc).isoformat(),"private_only":True,"publication_approved":False,
             "standards":STANDARDS,"tests":{},"scope":"Synthetic technical probes and existing receipts, not a complete episode or release approval."}
    path=dest/"batch_results.json"
    def save():
        tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(receipt,indent=2,default=str));tmp.replace(path)
    def test(name,fn):
        print("\n=== "+name+" ===",flush=True);start=time.monotonic()
        try:status,details=fn()
        except Blocked as exc:status,details="blocked",str(exc)
        except Exception as exc:status,details="failed",f"{type(exc).__name__}: {exc}"
        receipt["tests"][name]={"status":status,"details":details,"seconds":round(time.monotonic()-start,1)}
        save();print(status.upper()+": "+str(details)[:350],flush=True)
    def command(name,args,timeout=600):
        log=dest/(name+".log")
        with log.open("wb") as f:
            p=subprocess.run(args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,timeout=timeout)
        if p.returncode:raise RuntimeError(f"Exit {p.returncode}; see {log}")
        return str(log)
    def preflight():
        from legacy_production_bridge import preflight
        cfg=preflight()
        details={"tools":cfg.get("tools"),"approved_voice_references":cfg.get("voice_samples_present"),
                 "voice_runtime_present":cfg.get("voice_runtime_present"),"free_gb":round(shutil.disk_usage(dest).free/1e9,2)}
        return ("passed" if all((cfg.get("tools") or {}).values()) and details["free_gb"]>=18 else "blocked"),details
    def regression():
        return "passed",validate_code(ROOT,dest/"unit_tests.log")
    def writer():
        from research import OllamaClient
        from staged_documentary import draft_sections,DRAFT_SCHEMA
        from types import SimpleNamespace
        from urllib.request import urlopen
        with urlopen("http://127.0.0.1:11434/api/tags",timeout=8) as f:
            installed={x["name"] for x in json.load(f).get("models",[])}
        model=next((m for m in (os.getenv("JINXD_WRITER_MODEL","qwen3:4b"),"qwen3:4b","qwen3:1.7b","qwen3:0.6b") if m in installed),None)
        if not model:raise Blocked("No supported installed local writer. No download attempted.")
        fixture=SimpleNamespace(title="FICTIONAL acceptance-test hearing",publisher="Synthetic test",published_at="2026-01-01",
            url="https://example.invalid/test-only",content="Fictional test only. A library committee considered a disputed room booking. The booking log showed a duplicate reservation. A witness said the calendar was not updated. The committee reviewed both parties' written statements and postponed its decision. No criminal charge or legal finding exists in this fixture.")
        p=SimpleNamespace(case_info={"case_name":"Fictional library booking test"},target_duration=60)
        client=OllamaClient(model=model,timeout=180,num_ctx=6144,num_predict=1024,response_format=DRAFT_SCHEMA)
        client.fallback_model=""
        scenes,gaps=draft_sections(client,p,"Synthetic test only; do not make a real-world claim.",[fixture],
              progress=lambda x:print(x,flush=True),compact=True,stages=(("case_breakdown","Explain only the booking-log discrepancy."),("host_exchange","Have hosts discuss the different witness statement and postponed decision without repeating the booking discrepancy.")))
        (dest/"writer_fixture.json").write_text(json.dumps({"synthetic":True,"model":model,"scenes":scenes,"gaps":gaps},indent=2))
        if len(scenes)<2:return "failed","Writer did not produce two distinct scenes; inspect writer_fixture.json."
        from crushd_show_direction import episode_direction_audit
        audit=episode_direction_audit(scenes)
        return ("review_required" if audit["issues"] else "passed"),{"model":model,"scenes":len(scenes),"issues":audit["issues"],"fixture":str(dest/"writer_fixture.json")}
    def visual():
        if shutil.disk_usage(dest).free<18_000_000_000:raise Blocked("18 GB free-space reserve")
        from diamond_creative_tools import illustration
        row=illustration(dest,"TEST","courtroom","https://example.invalid/test-only","Synthetic generic setting; no case depiction.",3)
        receipt["visual_asset"]=row["output"];save()
        return ("passed" if row.get("renderer")=="blender_3d_still_ffmpeg_motion" else "review_required"),row
    def render():
        if not receipt.get("visual_asset"):raise Blocked("Visual fixture unavailable")
        from project_manager import Project
        from render import render_project
        from crushd_caption_qc import verify
        p=Project("Synthetic HUD and caption probe",str(dest/"render_fixture"))
        p.case_info={"private_review_only":True,"publication_hold":True}
        tone=dest/"test_tone.wav"
        command("tone",["ffmpeg","-nostdin","-v","error","-f","lavfi","-i","sine=frequency=440:duration=3","-c:a","pcm_s16le",str(tone)],30)
        v=p.add_asset("video",receipt["visual_asset"],duration=3,rights_status="owned",copy_to_project=False)
        audio=p.add_asset("audio",str(tone),duration=3,rights_status="owned",copy_to_project=False)
        p.timeline=[{"asset_id":v["id"],"role":"video","start":0,"duration":3,"source_start":0,"mute_source":True,
                     "hud":{"title":"TEST ONLY","text":"Clear-glass HUD · synthetic visual"}},
                    {"asset_id":audio["id"],"role":"audio","start":0,"duration":3,"source_start":0}]
        srt=p.root/"captions.srt";srt.write_text("1\n00:00:00,300 --> 00:00:02,700\nSYNTHETIC CAPTION TEST\n")
        p.save()
        video=dest/"HUD_CAPTION_PRIVATE_TEST.mp4"
        render_project(p,str(video),width=1920,height=1080,fps=24)
        qc=verify(video,srt,1920,1080,notice_end=0)
        decode=validate_render(video,3,notice_seconds=0)
        loudness=inspect_loudness(video,3)
        return ("passed" if qc["status"]=="sampled_visible" and decode["status"]=="decoded" else "failed"),{"video":str(video),"caption_qc":qc,"decode":decode,"loudness":loudness,"note":"Synthetic tone, not a final loudness or dialogue-quality test."}
    def queue():
        from crushd_animation_handoff import digest,probe
        root=SHARED/"Director_Queue"
        if not root.is_dir():raise Blocked("Shared CrUsH-3d queue unavailable")
        queued=0;rendered=[];invalid=[]
        for folder in sorted(root.iterdir()):
            if not folder.is_dir() or folder.is_symlink():continue
            job=read_json(folder/"job.json")
            if not job:continue
            queued+=1
            result=read_json(folder/"result.json")
            if not result:continue
            try:
                video=folder/"animation.mp4"
                if result.get("status")!="rendered_pending_review" or result.get("video_sha256")!=digest(video) or result.get("job_id")!=job.get("job_id"):raise ValueError("Receipt/hash mismatch")
                info=probe(video)
                if not any(s["codec_type"]=="video" for s in info["streams"]):raise ValueError("No video stream")
                rendered.append(folder.name)
            except Exception as exc:invalid.append({"job":folder.name,"error":str(exc)[:200]})
        return ("failed" if invalid else "review_required" if rendered else "blocked"),{"queued":queued,"hash_checked_rendered_candidates":rendered,"invalid":invalid,"note":"Existing outputs only; GPU worker, visual identity and lip sync need actual review."}
    def saved_case():
        p,c=private_workspace(normalize_episode(a.episode))
        if not p:raise Blocked("No matching private workspace")
        reports=sorted(p.glob("auto_builds/*/build_report.json"),key=lambda x:x.stat().st_mtime,reverse=True)
        if not reports:raise Blocked("No saved build report")
        r=read_json(reports[0])
        return "review_required",{"workspace":str(p),"engine_report":str(reports[0]),"stage":r.get("stage"),"status":r.get("status"),"errors":r.get("errors"),"script_gate":r.get("script_editorial_gate"),"output":r.get("output")}
    save()
    with (REPORTS/"studio_job.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            test("job_lock",lambda:("blocked","Existing production active; no test render started."))
            print("BATCH RESULTS: "+str(path));return 2
        for name,fn in (("runtime_and_tools",preflight),("repository_regression",regression),("local_writer_and_conversation",writer),
                        ("3d_illustration_and_ffmpeg",visual),("1080p_hud_caption_audio_render",render),("animation_return_receipts",queue),
                        ("saved_case_editorial_and_render_state",saved_case)):
            test(name,fn)
    def voices():
        if a.skip_voice:raise Blocked("Voice probe explicitly skipped")
        p,_=private_workspace(normalize_episode(a.episode))
        if not p:raise Blocked("No matching private workspace")
        return "review_required",{"log":command("approved_host_voice_probe",[sys.executable,"crushd_host_voice_test.py",str(p)],900),
                                 "note":"Audio produced by the approved local voice engine; listen for identity and quality."}
    test("three_approved_host_voices",voices)
    for name,note in {"live_gpu_reenactment":"No verified general full-scene GPU renderer; existing host-shot worker is separate.",
                      "release_and_legal":"Independent source-linked review, rights, caption wording, final watch-through and publication approval remain required.",
                      "marketing_sales_accounting":"Standards recorded; no live commercial workflow or publishing exercised."}.items():
        test(name,lambda note=note:("blocked",note))
    print("\nBATCH RESULTS: "+str(path),flush=True)
    print("Passed/failed/blocked/review-required:",{s:sum(t["status"]==s for t in receipt["tests"].values()) for s in ("passed","failed","blocked","review_required")},flush=True)
    subprocess.run(["open",str(dest)],check=False) if sys.platform=="darwin" else None
    return 2 if any(t["status"]=="failed" for t in receipt["tests"].values()) else 0
if __name__=="__main__":sys.exit(main())
