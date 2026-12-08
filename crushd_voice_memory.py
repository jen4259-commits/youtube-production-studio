"""Local studio memory and intent routing. Model proposes actions; fixed handlers execute."""
from __future__ import annotations
import json, os, re, tempfile, urllib.request
from pathlib import Path
from datetime import datetime, timezone

HOME=Path.home()
ROOT=Path(__file__).resolve().parent
MEMORY=HOME/"Library/Application Support/CrUsH-3d/voice_history.json"
PROFILE="""Jen is the executive producer of JiN-Xd Productions and The Other Side.
Speak warmly and directly. She prefers natural spoken conversation, short actionable replies,
minimal typing, local/free tools first, no unnecessary repeat questions or setup loops.
JiN-Xd produces evidence-first true-crime documentaries with Karma, Anon and Justice.
Anon supports ethical policing and the badge; his fictional retirement followed witnessing too much misconduct. He fairly explains good and bad policing. Justice is a fictional defense attorney who defends the law and due process, not necessarily a person's conduct. Karma asks the audience's hard questions and centers affected people. No host claims firsthand case involvement or actual credentials.
Keep exact approved voices, opening, character identities and wardrobe. Preserve original evidence
audio and context; avoid filler. Respect victims, defense attorneys and due process. Distinguish
allegations, arguments, evidence and findings; never manufacture guilt. Review the five legal
segments and all 14 legal integrity categories. Private research and builds are authorized.
Publication, spending and destructive actions are separate. Do not claim work succeeded without
receipts. Do not assume every request is about episode two. Ask only if the action or case is unclear.
The studio can run private production, research, resume, local coding, diagnostics, job status,
legal and supervisor reviews, idea capture, open saved renders/reports/animation queue and storage checks.
Local conversational assistant is separate from ChatGPT, and cannot access its full chat history."""
def load_history():
    try:
        if MEMORY.is_symlink() or MEMORY.stat().st_size>1_000_000:return []
        rows=json.loads(MEMORY.read_text())
        return [r for r in rows if isinstance(r,dict) and r.get("role") in {"user","assistant"} and isinstance(r.get("content"),str)][-100:]
    except (OSError,ValueError,TypeError):return []
def save_turn(history,text,answer):
    history.extend([{"role":"user","content":str(text)[:5000]},{"role":"assistant","content":str(answer)[:5000]}])
    del history[:-100]
    MEMORY.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,name=tempfile.mkstemp(prefix=".history-",dir=MEMORY.parent)
    try:
        with os.fdopen(fd,"w") as f:json.dump(history,f,ensure_ascii=False,indent=2)
        os.replace(name,MEMORY)
    finally:
        Path(name).unlink(missing_ok=True)
def clear_history():
    MEMORY.unlink(missing_ok=True)
def context(history,studio):
    rows=history[-10:]
    return {"recent_turns":rows,"active_job":getattr(studio,"label","") or "",
            "selected_episode":getattr(studio,"selected_episode","") or "",
            "selected_title":getattr(studio,"selected_title","") or "",
            "job_running":bool(studio.proc is not None and studio.proc.poll() is None)}
def propose(text,history,studio,model):
    """Route natural language to a typed action; never execute arbitrary model output."""
    prompt=PROFILE+"""
Classify the user's current request. Return one JSON object with action, episode, case, task.
Actions: chat, produce, research, resume, jobs, supervisor, legal, open, report, queue,
storage, git, diagnostics, tests, ideas, save_idea, code, cancel.
Only select produce/research/resume when the user actually requests that action.
Questions about an episode, or mentions without an action, are chat, not commands.
Use context for references like 'that one' ONLY if it clearly identifies a selected episode.
For code use the actual requested coding task. Never infer cancel from unrelated words.
Never generate shell commands. Unknown or ambiguous requests are chat.
"""
    body={"model":model,"messages":[{"role":"system","content":prompt},
          {"role":"user","content":json.dumps({"context":context(history,studio),"request":text},ensure_ascii=False)}],
          "format":"json","stream":False,"think":False,"options":{"temperature":0,"num_ctx":4096,"num_predict":220}}
    try:
        req=urllib.request.Request("http://127.0.0.1:11434/api/chat",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=40) as resp:
            row=json.loads(json.load(resp)["message"]["content"])
        return row if isinstance(row,dict) else {}
    except (OSError,ValueError,KeyError,TypeError):return {}
def translate(row,text):
    """Validate typed actions and require explicit intent for state changes."""
    a=row.get("action")
    t=text.casefold()
    # Read-only actions can be inferred from natural language, except explicit commands
    # are handled first by the deterministic parser.
    reads={"jobs":"job status","supervisor":"supervisor status","legal":"check legal department",
           "storage":"check storage","git":"check git status","ideas":"read my saved ideas"}
    if a in reads:return reads[a]
    triggers={"produce":r"\b(produce|build|make|start|create|render)\b",
              "research":r"\b(research|investigate|find sources|look into|plan)\b",
              "resume":r"\b(resume|continue|finish|pick up)\b"}
    if a in triggers and re.search(triggers[a],t):
        # Do not treat a question about how to build as an instruction to start.
        if re.search(r"^\s*(how|why|what|when|is|was|did|does|has|have|are|will)\b",t):return None
        n=row.get("episode")
        case=row.get("case")
        if isinstance(n,int) and not isinstance(n,bool) and 1<=n<=200:
            return f"{a} episode {n}"+(f", {case.strip()}" if isinstance(case,str) and case.strip() else "")
        if isinstance(n,str) and re.fullmatch(r"(?:EP-)?\d{1,3}",n,re.I):
            return f"{a} episode {n}"+(f", {case.strip()}" if isinstance(case,str) and case.strip() else "")
        if isinstance(case,str) and 2<=len(case.split()) and len(case)<=250:return f"{a} {case}"
    # Do not use the model to infer destructive operations or execute generated code.
    return None
