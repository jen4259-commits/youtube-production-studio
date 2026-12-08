"""One-run approved cast installation. Run from the existing Diamond checkout on the Mac.
No paid services, publication, source-media removal or permanent deletion."""
from pathlib import Path
import hashlib, json, os, shutil, subprocess, sys, tempfile, time, uuid, re

ROOT=Path.cwd()
HOME=Path.home()
BASE=HOME/"Library/Application Support/CrUsH-3d/voices"
MASTER=BASE/"Approved_Master_Library"
HASHES={
"Karma_Approved_Master.wav":"ef0c8e86d240e997788d5be98580cc9cecd4e6faf6fa295ee8e87879b4e50255",
"Anonymous_Approved_Master.wav":"57594fdc77643417510575f4995d6a2196edc41b1e8085b8357cc9f7c926e58b",
"Justice_Approved_Master.wav":"c9c20dd8a2f20bcdf4fb34735098b1c63e1e502f3bd92507595c60cd07af53ff",
"Karma_Approved_Reference.png":"acb65ecebd41628d14ad9b2c94dd9d15c8bec85ae52b1ff8af42149902c50963",
"Anonymous_Approved_Reference.png":"c2c5cc0d114d1b968097271dad97e14f84647dff9d13a9cd1dff2eacf5f83cca",
"Justice_Approved_Reference.png":"877a5a3b6f924d62b71e77cacec7666f920c071994e63570bda08f905e0230a4",
"Cast_Wide_Approved_Reference.png":"3a9085abdafd87caa30c9089e27b0c0ea689a27d94d741b3256300cc53646a59"}
ROLES={"karma":"Karma","anon":"Anonymous","justice":"Justice"}
WORDS={"karma":"Every story has another side.","anon":"Let's look at the evidence in context."}
ENV=dict(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",JINXD_TTS_PROVIDER="local",
         AI_PROVIDER="ollama",OLLAMA_MODEL="qwen3:1.7b",OLLAMA_NUM_CTX="8192",PYTHONUNBUFFERED="1")
os.environ.update(ENV)
os.environ.setdefault("CRUSH3D_SHARED_ROOT",str(HOME/"Library/CloudStorage/GoogleDrive-jen4259@gmail.com/My Drive/CrUsH-3d"))

def sha(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def run(*args, **kw):
    return subprocess.run([str(a) for a in args],check=True,**kw)

def valid(p):
    return p.is_dir() and all((p/n).is_file() and sha(p/n)==h for n,h in HASHES.items())

def locate():
    if valid(MASTER):return MASTER
    for line in subprocess.run(["mdfind","-name","JiN-Xd_Master_Host_Identity_Library"],capture_output=True,text=True).stdout.splitlines():
        p=Path(line)
        if valid(p):return p
    p=Path(run("osascript","-e",'POSIX path of (choose folder with prompt "Choose the existing Master Host Identity Library folder")',capture_output=True,text=True).stdout.strip())
    if not valid(p):raise SystemExit("Selected folder does not contain the seven exact approved assets. No replacement selected.")
    return p

def replace_once(s,a,b):
    if s.count(a)!=1:raise RuntimeError("Unexpected production source; refusing an ambiguous patch.")
    return s.replace(a,b,1)

def prepare_patch():
    v=ROOT/"crushd_voice_identity.py"
    b=ROOT/"legacy_production_bridge.py"
    vs=v.read_text();bs=b.read_text()
    if "# APPROVED_CAST_LOCK_V1" in bs:
        if "def load_role(" not in vs:raise RuntimeError("Partial prior patch detected.")
        return {}
    if "def load_role(" in vs:raise RuntimeError("Unexpected existing role resolver.")
    vs+='''
# Approved master library: one exact reference and transcript per host.
def load_role(role):
    if role not in {"karma","anon","justice"}:
        raise ValueError("Unknown host role")
    p=registry().with_name(role+".json")
    row=json.loads(p.read_text(encoding="utf-8"))
    ref=Path(row["reference"]).expanduser()
    text=row["reference_text"]
    if row.get("approved") is not True or not isinstance(text,str) or not text.strip():
        raise ValueError("Approved reference and exact transcript required: "+role)
    if not ref.is_file() or hash_file(ref)!=row["reference_sha256"]:
        raise ValueError("Approved reference missing or changed: "+role)
    ident=hashlib.sha256((row["reference_sha256"]+"\\n"+text).encode()).hexdigest()
    return ref,text,ident
'''
    a=bs.index("    samples={role:host/file")
    z=bs.index('    return {"scripts":',a)
    bs=bs[:a]+'''    # APPROVED_CAST_LOCK_V1
    from crushd_voice_identity import load_role
    samples={}
    voice_errors={}
    for role in ("karma","anon","justice"):
        try: samples[role]=load_role(role)[0]
        except (OSError,ValueError,KeyError,TypeError) as exc:voice_errors[role]=str(exc)
    justice_error=voice_errors.get("justice")
'''+bs[z:]
    bs=replace_once(bs,'{**{role:path.is_file() for role,path in samples.items()},"justice":justice_error is None}',
                    '{role:role in samples for role in ("karma","anon","justice")}')
    a=bs.index('    role_files={k:Path(v) for k,v in config["voice_samples"].items()}')
    z=bs.index("    for role in needed:",a)
    bs=bs[:a]+'''    from crushd_voice_identity import load_role
    needed={t["speaker"] for s in project.scenes for t in s.get("dialogue",[])}
    identities={role:load_role(role) for role in needed}
    role_files={role:entry[0] for role,entry in identities.items()}
'''+bs[z:]
    bs=replace_once(bs,'    sample_hashes={role:file_hash(role_files[role]) for role in needed}\n    if justice:sample_hashes["justice"]=justice[2]',
                    '    sample_hashes={role:identities[role][2] for role in needed}')
    a=bs.index("        if justice:\n",bs.index("    resolver=getattr(voices,"))
    z=bs.index("        voices.generate_batch_clones(jobs)",a)
    bs=bs[:a]+'''        if needed:
            if not callable(resolver):raise RuntimeError("Original voice runtime has no approved-reference resolver.")
            def resolve_role(role):
                if role not in identities:raise ValueError("Unapproved host role: "+role)
                return identities[role][0],identities[role][1]
            voices._resolve_sample_and_ref=resolve_role
'''+bs[z:]
    bs=replace_once(bs,"        if justice and callable(resolver):voices._resolve_sample_and_ref=resolver",
                    "        if needed and callable(resolver):voices._resolve_sample_and_ref=resolver")
    for p,s in ((v,vs),(b,bs)):compile(s,str(p),"exec")
    return {v:vs,b:bs}

def write_atomic(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_name("."+p.name+"."+uuid.uuid4().hex)
    t.write_text(data,encoding="utf-8")
    t.replace(p)

def justice_words():
    p=MASTER/"Justice_Transcript.txt"
    reg=BASE/"justice.json"
    if p.is_file() and reg.is_file():
        row=json.loads(reg.read_text())
        if (row.get("approved") is True and row.get("reference_sha256")==HASHES["Justice_Approved_Master.wav"]
            and row.get("reference_text")==p.read_text().strip() and p.read_text().strip()):
            return p.read_text().strip()
    draft=""
    from legacy_production_bridge import preflight,transcript_cues
    config=preflight()
    with tempfile.TemporaryDirectory() as tmp:
        srt=Path(tmp)/"justice.srt"
        runner=Path(config["scripts"])/"faster_whisper_runner.py"
        try:
            run(config["whisper_python"],runner,MASTER/"Justice_Approved_Master.wav",srt,
                "--model",os.getenv("JINXD_WHISPER_MODEL","small"),"--coverage",Path(tmp)/"coverage.json")
            draft=" ".join(x["text"] for x in transcript_cues(srt))
        except (OSError,subprocess.CalledProcessError,ValueError) as e:
            print("Offline transcript draft unavailable:",e,flush=True)
    run("afplay",MASTER/"Justice_Approved_Master.wav")
    script='on run argv\nset d to display dialog "Confirm the exact words Justice just spoke. Edit if necessary." default answer (item 1 of argv) buttons {"Cancel", "Approve"} default button "Approve"\nreturn text returned of d\nend run'
    words=run("osascript","-e",script,"--",draft,capture_output=True,text=True).stdout.strip()
    if not words:raise SystemExit("Exact Justice transcript required; no voice registered.")
    return words

def cleanup(source):
    allowed=set(HASHES.values())|{"5def98864079bec8820d2a5c58ef32dc4b0e4a3586f9bdf775954c9b57288a8e",
      "4887451cfe228b734df3a994fc6692bf1f0d18d6e46b98a7c34a38fff4f0122b",
      "1015b5127d59f26777e9ad5ce474fd427919dbe232311b7368d17017ae7be12d"}
    trash=HOME/".Trash"
    if not trash.is_dir():return
    for p in (HOME/"Downloads").iterdir():
        if p.is_symlink() or p.resolve() in (source.resolve(),MASTER.resolve()):continue
        try:
            if p.is_file() and p.stat().st_size<20_000_000 and sha(p) in allowed:
                shutil.move(str(p),str(trash/(uuid.uuid4().hex[:8]+"_"+p.name)))
                print("Duplicate moved to Trash:",p.name)
            elif p.is_dir() and p.name.startswith("JiN-Xd_Master_Host_Identity_Library") and valid(p):
                entries=list(p.iterdir())
                # Preserve any directory containing a transcript or other unique material.
                if all(f.is_file() and not f.is_symlink() and f.name in HASHES and sha(f)==HASHES[f.name] for f in entries):
                    shutil.move(str(p),str(trash/(uuid.uuid4().hex[:8]+"_"+p.name)))
                    print("Duplicate folder moved to Trash:",p.name)
        except OSError as e:print("Preserved:",p.name,e)

def main():
    if not (ROOT/"diamond_cli.py").is_file():raise SystemExit("Run from the Diamond production checkout.")
    sys.path.insert(0,str(ROOT))
    patches=prepare_patch()
    source=locate()
    MASTER.mkdir(parents=True,exist_ok=True)
    for n,h in HASHES.items():
        dest=MASTER/n
        if dest.exists():
            if sha(dest)!=h:raise SystemExit("Existing master differs: "+str(dest))
        else:shutil.copy2(source/n,dest)
    if not valid(MASTER):raise SystemExit("Master verification failed.")
    print("Seven exact master assets verified and installed:",MASTER,flush=True)
    WORDS["justice"]=justice_words()
    backups=BASE/("backup-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6])
    backups.mkdir()
    for p in list(patches)+[BASE/(r+".json") for r in ROLES]+[MASTER/(n+"_Transcript.txt") for n in ROLES.values()]:
        if p.is_file():shutil.copy2(p,backups/p.name)
    for role,n in ROLES.items():
        p=MASTER/(n+"_Approved_Master.wav")
        write_atomic(MASTER/(n+"_Transcript.txt"),WORDS[role]+"\n")
        write_atomic(BASE/(role+".json"),json.dumps({"reference":str(p),"reference_text":WORDS[role],
          "reference_sha256":sha(p),"approved":True},indent=2))
    for p,s in patches.items():write_atomic(p,s)
    # Reload in a fresh process, verify all identities and exact runtime paths.
    try:
        run(sys.executable,"-c",'from crushd_voice_identity import load_role; from legacy_production_bridge import preflight; c=preflight(); assert all(c["voice_samples_present"].values()); assert all(c["voice_samples"][r]==str(load_role(r)[0]) for r in ("karma","anon","justice")); print("All three approved references connected.")')
    except Exception:
        for p in patches:
            if (backups/p.name).exists():shutil.copy2(backups/p.name,p)
        raise
    cleanup(source)
    print("Prior files backed up:",backups,flush=True)
    reports=HOME/"JiNXd_Diamond_Diagnostics/Launcher/reports/workspaces"
    workspace=reports/"case_batch_dac70bc11795"
    if not (workspace/"project.json").is_file():
        raise SystemExit("Master voices connected; existing private voice test workspace unavailable.")
    existing=set(workspace.glob("host_voice_tests/*/voice_test_receipt.json"))
    run(sys.executable,ROOT/"crushd_host_voice_test.py",workspace)
    fresh=set(workspace.glob("host_voice_tests/*/voice_test_receipt.json"))-existing
    if len(fresh)!=1:raise SystemExit("Master voices connected; cannot identify unique new voice receipt.")
    receipt=next(iter(fresh))
    parts=json.loads(receipt.read_text())["parts"]
    from project_manager import Project
    from crushd_wardrobe import choose
    from crushd_animation_handoff import export_jobs
    project=Project("Private cast animation smoke test",str(receipt.parent))
    project.case_info={"episode":"CAST-TEST","wardrobe":choose("EP-01"),
                       "private_review_only":True,"publication_hold":True}
    project.scenes=[{"id":"host_voice_test","section_type":"host_exchange","direction":{"presentation":"animated_host"},
                     "dialogue":[{"speaker":p["speaker"],"text":p["text"]} for p in parts]}]
    shared=Path(os.environ["CRUSH3D_SHARED_ROOT"])
    if not (shared/"Director_Queue").is_dir():raise SystemExit("Voice test complete; existing Drive queue not accessible.")
    report=export_jobs(project,parts,shared)
    write_atomic(receipt.parent/"cast_animation_queue.json",json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    print("Voice generation and queue handoff complete. GPU render and listening review still required.",flush=True)
    subprocess.run(["say","The master cast is connected. The private voice test is complete. Animation jobs are queued."])
    subprocess.run(["open",str(receipt.parent)])

if __name__=="__main__":main()
