"""One-step private preview worker on the existing CrUsH durable queue."""
from __future__ import annotations
import argparse
import html
import json
import re
import shutil
from pathlib import Path
from .enterprise_foundation import media_proof, sha256_file
from .usd_shot_factory import checked, run
from .studio_controls import preflight
from crushd_operations_queue import Queue

PODS={
"Command and clearance":[("chief_of_staff","executive_command"),("finops","production_finance"),("legal","legal"),("accessibility","localization")],
"Story and performance":[("showrunner","showrunning"),("script_compiler","script_appearance"),("voice_cast","talent_management"),("facial_performance","facial_animation")],
"Art and animation":[("production_design","art_direction"),("wardrobe","wardrobe"),("body_motion","advanced_character_physics")],
"Camera and finishing":[("dp","cinematography"),("render_farm","render_engineering"),("editorial","editorial"),("sound","music_sound"),("qc","independent_qa")],
"Distribution and sustaining":[("growth","zero_dollar_commerce"),("liveops","post_release")]
}
KIND="usd_private_preview"
def load_receipt(path,digest):
    p=checked(path,digest)
    r=json.loads(p.read_text(encoding="utf-8"))
    if r.get("status")!="USD_COMPOSED_ONLY" or not 1<=len(r.get("shots",[]))<=12:
        raise ValueError("Only a composed 1-12 shot private preview is supported")
    seen=set()
    for row in r["shots"]:
        ident=row["shot_id"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",ident) or ident in seen:
            raise ValueError("Invalid or repeated shot")
        seen.add(ident)
        folder=p.parent/ident
        if Path(row["stage"]).resolve()!=folder/"shot.usda":
            raise ValueError("Stage is not in expected receipt folder")
        if not {"base.usda","shot.usda"}.issubset(row["files"]):
            raise ValueError("Missing USD layer hashes")
        for name,d in row["files"].items():
            if not re.fullmatch(r"[A-Za-z0-9_.-]+",name) or name in {".",".."}:
                raise ValueError("Invalid asset name")
            asset=folder/name
            if asset.is_symlink() or asset.resolve().parent!=folder.resolve():
                raise ValueError("Asset escapes shot bundle")
            checked(asset,d)
    return r

def enqueue(q,receipt,destination):
    p=Path(receipt).resolve(strict=True)
    digest=sha256_file(p)
    load_receipt(p,digest)
    out=Path(destination).resolve()
    if out.exists(): raise FileExistsError(out)
    return q.enqueue(KIND,{"receipt":str(p),"receipt_sha256":digest,"destination":str(out)})

def render_preview(payload):
    r=load_receipt(payload["receipt"],payload["receipt_sha256"])
    root=Path(payload["destination"])
    if shutil.disk_usage(root.parent).free<2_000_000_000:
        raise RuntimeError("Insufficient scratch disk")
    blender,ffmpeg=shutil.which("blender"),shutil.which("ffmpeg")
    if not blender or not ffmpeg: raise RuntimeError("Missing render or encoding tool")
    root.mkdir(mode=0o700,exist_ok=False)
    frames=[]
    for i,row in enumerate(r["shots"]):
        frame=root/f"shot_{i+1:03d}.png"
        run([blender,"-b","--python-exit-code","1","--python",Path(__file__).with_name("usd_preview_blender.py"),"--",row["stage"],frame],timeout=240)
        if not frame.is_file() or frame.stat().st_size<100: raise ValueError("Render missing")
        # Decode the PNG and inspect brightness without requiring Pillow.
        probe=subprocess_bytes(ffmpeg,frame)
        if len(probe)!=1 or probe[0]<3: raise ValueError("Preview appears black")
        frames.append({"shot_id":row["shot_id"],"file":frame.name,"sha256":sha256_file(frame)})
    # A two-second still per shot with explicitly silent audio, never a spoken/animated master.
    clips=[]
    for i,frame in enumerate(frames):
        clip=root/f"preview_{i+1:03d}.mp4"
        run([ffmpeg,"-nostdin","-v","error","-loop","1","-framerate","12","-i",root/frame["file"],
             "-f","lavfi","-i","anullsrc=r=48000:cl=stereo","-t","2","-c:v","libx264","-pix_fmt","yuv420p",
             "-c:a","aac","-movflags","+faststart",clip],timeout=60)
        media_proof(clip,1.9)
        clips.append(clip)
    concat=root/"preview.ffconcat"
    concat.write_text("ffconcat version 1.0\n"+"".join("file "+p.name+"\n" for p in clips))
    master=root/"PRIVATE_STILL_PREVIEW.mp4"
    run([ffmpeg,"-nostdin","-v","error","-f","concat","-safe","1","-i",concat,"-c","copy","-movflags","+faststart",master],timeout=60)
    proof=media_proof(master,len(clips)*2-.1)
    load_receipt(payload["receipt"],payload["receipt_sha256"])
    result={"status":"VERIFIED_STILL_PREVIEW","media":proof,"frames":frames,"source_receipt_sha256":payload["receipt_sha256"],
            "audio_kind":"synthetic_silence","animated":False,"lip_sync_verified":False,"publication_authorized":False,"paid_credits_used":0}
    receipt=root/"preview_receipt.json"
    receipt.write_text(json.dumps(result,indent=2))
    return result

def subprocess_bytes(ffmpeg,frame):
    import subprocess
    return subprocess.run([ffmpeg,"-v","error","-i",str(frame),"-vf","scale=1:1,format=gray","-frames:v","1","-f","rawvideo","pipe:1"],
                          check=True,capture_output=True,timeout=30).stdout

def work_once(q):
    job=q.claim(lease_seconds=7200,kind=KIND)
    if not job: return {"status":"IDLE_OR_PAUSED"}
    try:
        result=render_preview(job["payload"])
        q.finish(job["id"],job["lease"],result,complete=True)
        return result
    except Exception as exc:
        result={"status":"HELD","reason":str(exc)[:500],"publication_authorized":False}
        q.finish(job["id"],job["lease"],result,complete=False)
        return result

def dashboard(q,path):
    """Static private snapshot; actual queue status, not fake live telemetry."""
    state=q.status();health=preflight()
    esc=lambda value:html.escape(str(value),quote=True)
    rows=[]
    for job in state["jobs"]:
        if job["kind"]!=KIND: continue
        try: result=json.loads(job["result"] or "{}")
        except ValueError: result={}
        verified=False
        if job["state"]=="complete" and result.get("status")=="VERIFIED_STILL_PREVIEW":
            try:
                media=result["media"]
                media_proof(media["path"],expected_sha256=media["sha256"])
                verified=True
            except Exception: pass
        rows.append("<tr><td>"+esc(job["id"][:12])+"</td><td>"+esc(job["state"])+"</td><td>"+esc("Verified still preview" if verified else "Not verified")+"</td></tr>")
    pods="".join("<section><h2>"+esc(pod)+"</h2>"+"".join("<div class='agent'><span>"+esc(role.replace("_"," ").title())+"</span><small>"+esc(dept)+"</small></div>" for role,dept in agents)+"</section>" for pod,agents in PODS.items())
    markup="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CrUsH | Obsidian Diamond</title><style>
    :root{color-scheme:dark;font-family:-apple-system,BlinkMacSystemFont,system-ui,sans-serif;background:#0b0d10;color:#e8e9f2}
    *{box-sizing:border-box}body{max-width:1200px;margin:auto;padding:26px;background:radial-gradient(ellipse at top right,#211536 0,transparent 42%),#0b0d10}
    header{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;border-bottom:1px solid #ffffff16;padding-bottom:18px}
    h1{font-size:26px;letter-spacing:-1px;margin:6px 0}h2{font-size:15px;color:#d7d0f7}p,small{color:#b6b7c8}small{font-size:11px}
    .stamp{border:1px solid #7ccddd55;color:#96dce9;padding:8px 12px;border-radius:30px;font-size:12px}
    .metrics,.pods{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin:18px 0}
    section,.metric,.jobs{background:linear-gradient(145deg,#ffffff09,#ffffff03);border:1px solid #ffffff16;border-radius:15px;padding:15px;box-shadow:0 12px 36px #0003}
    .metric strong{display:block;font-size:28px;margin-top:8px;color:#e6d9ff;font-variant-numeric:tabular-nums}
    .agent{border-top:1px solid #ffffff10;padding:9px 0;display:flex;flex-direction:column;gap:3px;font-size:13px}
    table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:9px;text-align:left;border-bottom:1px solid #ffffff12}
    @media(max-width:600px){body{padding:15px}.metrics{grid-template-columns:1fr 1fr}.pods{grid-template-columns:1fr}}
    </style><body><header><div><small>JiN-Xd Productions · PRIVATE STUDIO</small><h1>CrUsH | Obsidian Diamond</h1><p>Production control snapshot · not a live feed</p></div><span class="stamp">ZERO PAID CREDITS · RELEASE OFF</span></header>"""
    markup+="<div class='metrics'>"+ "".join("<div class='metric'><small>"+esc(k)+"</small><strong>"+esc(v)+"</strong></div>" for k,v in [("Departments",health["department_count"]),("Registered capabilities",health["capability_count"]),("Agent roles",sum(map(len,PODS.values()))),("Disk free GB",round(health["disk_free_bytes"]/1e9,1))])+"</div>"
    markup+="<div class='jobs'><h2>USD preview queue</h2><table><tr><th>Job</th><th>State</th><th>Media proof</th></tr>"+("".join(rows) or "<tr><td colspan='3'>No preview jobs</td></tr>")+"</table></div><p>Agent mapping is not proof of active execution. All other engine integrations require individual tests.</p><div class='pods'>"+pods+"</div></body></html>"
    dest=Path(path)
    with dest.open("x",encoding="utf-8") as f: f.write(markup)
    return str(dest)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--queue",required=True,type=Path)
    sub=p.add_subparsers(dest="command",required=True)
    e=sub.add_parser("enqueue");e.add_argument("receipt");e.add_argument("destination")
    sub.add_parser("work-once")
    d=sub.add_parser("dashboard");d.add_argument("destination")
    a=p.parse_args();q=Queue(a.queue)
    try:
        if a.command=="enqueue": result={"job_id":enqueue(q,a.receipt,a.destination)}
        elif a.command=="work-once":result=work_once(q)
        else:result={"dashboard":dashboard(q,a.destination)}
        print(json.dumps(result,indent=2))
        return 1 if result.get("status")=="HELD" else 0
    finally:q.close()
if __name__=="__main__":
    raise SystemExit(main())
