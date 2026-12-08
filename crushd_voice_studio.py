"""Explicit spoken studio commands. No shell evaluation or model-generated commands."""
from __future__ import annotations
import json, os, re, shutil, signal, subprocess, sys, time, uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parent
REPORTS=Path.home()/"JiNXd_Diamond_Diagnostics"/"Launcher"/"reports"
JOBS=REPORTS/"voice_jobs"

def parse(text):
    t=" ".join(text.strip().split()).rstrip(".!?")
    t=re.sub(r"^(?:please|hey studio)[,: ]+","",t,flags=re.I)
    rules={
      "help":r"(?:what can you do|voice commands|help|list commands)",
      "supervisor":r"(?:supervisor status|studio supervisor|what needs to be done|what needs doing|what should we do next|quality control status|top priorities)",
      "jobs":r"(?:job status|production progress|what(?:'s| is) running|check (?:the )?jobs)",
      "cancel":r"(?:cancel|stop) (?:the )?(?:current )?studio job",
      "diagnostics":r"(?:run|start) (?:studio |production )?diagnostics",
      "tests":r"(?:run|start) (?:the )?(?:regression |production )?tests",
      "git":r"(?:check|show) (?:git|github|repository)(?: status)?",
      "legal":r"(?:check|show|read) (?:the )?legal (?:desk|department|review)(?: status)?",
      "ideas":r"(?:read|list|show) (?:my |the )?(?:saved )?ideas",
      "open":r"(?:open|show) (?:the )?latest (?:private )?(?:render|video|documentary)",
      "report":r"(?:open|show) (?:the )?latest (?:production )?report",
      "queue":r"(?:open|show) (?:the )?animation queue",
      "storage":r"(?:check|show) (?:disk|storage|free space)(?: space)?",
    }
    for action,pattern in rules.items():
        if re.fullmatch(pattern,t,re.I):return action,None,None
    m=re.fullmatch(r"(research|plan|produce|build|start|resume)\s+(?:episode|ep)[\s-]*(\d{1,3})(?:\s*[:,;-]\s*|\s+)?(.*)",t,re.I)
    if m:return m[1].lower(),int(m[2]),m[3].strip()
    # Whisper sometimes spells small episode numbers out instead of digits.
    m=re.fullmatch(r"(research|plan|produce|build|start|resume)\s+(?:episode|ep)\s+(one|two|three|four|five|six|seven|eight|nine|ten)(?:\s*[:,;-]\s*|\s+)?(.*)",t,re.I)
    if m:
        numbers="one two three four five six seven eight nine ten".split()
        return m[1].lower(),numbers.index(m[2].lower())+1,m[3].strip()
    return None

def read_json(p):
    try:
        if p.is_symlink() or p.stat().st_size>8_000_000:return {}
        row=json.loads(p.read_text(encoding="utf-8"))
        return row if isinstance(row,dict) else {}
    except (OSError,ValueError):return {}

def recent_batch():
    for p in sorted(REPORTS.glob("batch_*.json"),key=lambda p:p.stat().st_mtime,reverse=True):
        row=read_json(p)
        if row:return p,row
    return None,{}

def private_workspace(episode):
    from project_manager import Project
    base=(REPORTS/"workspaces").resolve()
    for p in sorted(base.glob("case_batch_*"),key=lambda p:p.stat().st_mtime,reverse=True):
        if p.is_symlink() or not (p/"project.json").is_file():continue
        try:
            project=Project.load(str(p))
            c=project.case_info
            if c.get("episode")!=episode or not all(c.get(k) is True for k in ("private_review_only","publication_hold","local_first_batch")):continue
            return p,c
        except (OSError,ValueError,KeyError,TypeError):continue
    return None,{}

class Studio:
    def __init__(self):
        self.proc=None;self.folder=None;self.label="";self.log=None;self.announced=False
    def status(self):
        if self.proc is None:
            p,row=recent_batch()
            return ("No voice-started job is running in this session. Last saved production report: "+str(row.get("status","unknown")).replace("_"," ")+".") if p else "No voice-started job or saved batch report was found."
        rc=self.proc.poll()
        if rc is None:return self.label+" is running. The full log is being saved."
        if self.log and not self.log.closed:self.log.close()
        if self.folder:
            receipt=self.folder/"receipt.json"
            receipt.write_text(json.dumps({"label":self.label,"exit_code":rc,"log":str(self.folder/"job.log")},indent=2))
        return self.label+(" finished with exit code zero. Review the output before release." if rc==0 else f" stopped with exit code {rc}. The log and existing work are preserved.")
    def launch(self,label,args):
        if self.proc is not None and self.proc.poll() is None:return "A voice-started studio job is already running. Ask for job status."
        if self.proc is not None:self.status()
        JOBS.mkdir(parents=True,exist_ok=True)
        self.folder=JOBS/(time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8])
        self.folder.mkdir(mode=0o700)
        self.log=(self.folder/"job.log").open("wb")
        self.label=label;self.announced=False
        env=os.environ.copy()
        env.update(PYTHONUNBUFFERED="1",JINXD_TTS_PROVIDER="local")
        try:
            self.proc=subprocess.Popen([sys.executable,*args],cwd=ROOT,env=env,stdout=self.log,stderr=subprocess.STDOUT,start_new_session=True)
        except Exception:
            self.log.close();raise
        return label+" started. You can keep talking to me and ask for job status. Publication remains off."
    def completion(self):
        if self.proc is not None and self.proc.poll() is not None and not self.announced:
            self.announced=True
            return self.status()
        return None
    def cancel(self):
        if self.proc is None or self.proc.poll() is not None:return "There is no running voice-started job to stop."
        os.killpg(self.proc.pid,signal.SIGTERM)
        return "I requested that this studio job stop. Existing files and logs are preserved."
    def dispatch(self,text):
        request=parse(text)
        if request is None:return None
        action,num,case=request
        if action=="help":return ("I can run diagnostics and regression tests, check Git status, read the legal desk, list saved ideas, "
            "check storage, read supervisor priorities, open the latest private render or report, and open the animation queue. "
            "Say research episode one using its number and case name, or produce episode one using its number and case name. "
            "For existing private work, say resume episode followed by its number. Say job status any time, "
            "or cancel studio job. To make code changes, say Code, followed by your task.")
        if action=="supervisor":
            from crushd_local_supervisor import summary
            return summary()
        if action=="jobs":return self.status()
        if action=="cancel":return self.cancel()
        if action in {"diagnostics","tests"}:
            return self.launch("Studio diagnostics" if action=="diagnostics" else "Studio regression tests",
                               ["diamond_cli.py","studio-acceptance"]+(["--tests"] if action=="tests" else []))
        if action=="git":
            def git(*args):
                return subprocess.run(["git",*args],cwd=ROOT,capture_output=True,text=True,check=True,timeout=15).stdout.strip()
            return "Local Git commit "+git("rev-parse","--short","HEAD")+". "+("There are local file changes." if git("status","--porcelain") else "The working tree is clean.")+" Remote GitHub status has not been checked."
        if action=="storage":return f"Free disk space is {shutil.disk_usage(ROOT).free/1e9:.1f} gigabytes."
        if action=="ideas":
            from crushd_idea_vault import recent
            rows=recent(5)
            return "Your five most recent saved ideas: "+"; ".join(str(x.get("text",""))[:280] for x in rows) if rows else "No saved ideas yet."
        if action=="queue":
            root=Path(os.getenv("CRUSH3D_SHARED_ROOT",str(Path.home()/"Library/CloudStorage/GoogleDrive-jen4259@gmail.com/My Drive/CrUsH-3d")))/"Director_Queue"
            if not root.is_dir():return "The shared animation queue is not accessible."
            subprocess.run(["open",str(root)],check=True)
            return "I opened the shared animation queue. Queue entries are not proof of completed renders."
        if action in {"report","open","legal"}:
            p,row=recent_batch()
            if not p:return "There is no saved private batch report yet."
            if action=="report":
                subprocess.run(["open",str(p)],check=True);return "I opened the latest production report."
            if action=="legal":
                from crushd_legal_desk import REQUIREMENTS,SEGMENTS
                report=read_json(Path(row.get("engine_report") or "/nonexistent"))
                legal=report.get("legal_desk") or report.get("legal_integrity") or {}
                if isinstance(legal,dict) and legal.get("path"):
                    legal=read_json(Path(legal["path"]))
                if not isinstance(legal,dict):legal={}
                if not legal:return f"The legal desk has {len(REQUIREMENTS)} review categories and {len(SEGMENTS)} recurring segments. I could not locate a review result in this batch report."
                checks=legal.get("checks",{})
                leads=sum(bool(v.get("leads")) for v in checks.values() if isinstance(v,dict))
                return f"Legal desk: {leads} categories have candidate leads. Independent editorial and legal review is required. Publication is not cleared."
            output=Path(row.get("output") or "/nonexistent").expanduser().resolve()
            project=Path(row.get("project") or "/nonexistent").expanduser().resolve()
            if not project.is_relative_to((REPORTS/"workspaces").resolve()) or not output.is_relative_to(project) or output.suffix.lower()!=".mp4" or not output.is_file():
                return "The latest report does not point to an existing private video inside its workspace."
            subprocess.run(["open",str(output)],check=True);return "I opened the latest saved private video for review."
        if action in {"research","plan","produce","build","start","resume"}:
            from crushd_assignments import normalize_episode,resolve,batch_arguments
            from jinxd_production import default_library_root
            episode=normalize_episode(str(num))
            if action=="resume":
                p,c=private_workspace(episode)
                if not p:return f"I could not find a private workspace for {episode}."
                if c.get("latest_private_review"):return "This workspace already has a private review video. It is preserved. Ask to open the latest private render."
                args=["diamond_batch_production.py","--episode",episode,"--case",c["case_name"],"--resume",str(p)]
                if c.get("recovery_request_id"):args+=["--request-id",str(c["recovery_request_id"])]
                if not c.get("local_only"):args+=["--allow-new-media"]
                return self.launch("Resuming "+episode,args)
            a=resolve(episode,default_library_root())
            if not case:
                return "Please include the case name after the episode number. The catalog title is "+(a.get("blueprint_title") or "not available")+"."
            try:args=batch_arguments(a,case,action in {"research","plan"})
            except ValueError as exc:return str(exc)
            return self.launch(("Research plan for " if action in {"research","plan"} else "Private production for ")+episode,["diamond_batch_production.py",*args])
        return None
