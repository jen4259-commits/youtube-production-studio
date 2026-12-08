"""Local-first voice-to-Codex coding jobs, in a separate disposable checkout."""
import json, os, re, shutil, signal, subprocess, time, uuid
from pathlib import Path

def coding_request(text):
    m=re.match(r"^\s*(?:code(?: this)?|coding task|use codex|codex)[\s,:-]+(.+)$",text,re.I|re.S)
    return m.group(1).strip() if m else ""

def run_task(root,task,stop,notify):
    root=Path(root).resolve()
    exe=shutil.which("codex")
    if not exe:return "Codex is not on your Mac's current path. I did not change any code."
    # Local provider only: never silently fall back to a metered cloud model.
    model=os.getenv("JINXD_CODE_MODEL",os.getenv("OLLAMA_MODEL","qwen3:1.7b"))
    ollama=shutil.which("ollama")
    if not ollama:return "The local Ollama runtime is unavailable. No cloud coding request was sent."
    installed=subprocess.run([ollama,"list"],capture_output=True,text=True,timeout=20,check=True).stdout
    if model not in {row.split()[0] for row in installed.splitlines()[1:] if row.split()}:
        return "The selected local coding model is not installed. I did not download a model or use cloud credits."
    jobs=Path.home()/"JiNXd_Diamond_Diagnostics"/"Voice_Coding"
    jobs.mkdir(parents=True,exist_ok=True,mode=0o700)
    run=jobs/(time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8])
    run.mkdir(mode=0o700)
    workspace=run/"workspace";log=run/"codex.log";answer=run/"answer.txt"
    subprocess.run(["git","clone","--no-local","--no-hardlinks",str(root),str(workspace)],capture_output=True,text=True,check=True,timeout=120)
    subprocess.run(["git","remote","remove","origin"],cwd=workspace,check=True)
    prompt=("Work only in this isolated JiN-Xd checkout. Implement the user's coding task where feasible. "
            "Do not change the active studio, external files, credentials, permissions or system settings. "
            "Do not install software, access paid services, publish, push, or delete user assets. "
            "Preserve existing features, approved voices and legal integrity. Run relevant local tests. "
            "Report real changes, tests and blockers concisely. No secrets in reports.\n\nUser task:\n"+task)
    env=os.environ.copy()
    for key in ("OPENAI_API_KEY","CODEX_API_KEY","ANTHROPIC_API_KEY"):env.pop(key,None)
    isolated=run/"codex_home";isolated.mkdir(mode=0o700);env["CODEX_HOME"]=str(isolated)
    cmd=[exe,"--ask-for-approval","never","exec","--oss","--local-provider","ollama","-m",model,
         "--sandbox","workspace-write","-c","sandbox_workspace_write.network_access=false",
         "--output-last-message",str(answer),"-"]
    with log.open("wb") as output:
        proc=subprocess.Popen(cmd,cwd=workspace,env=env,stdin=subprocess.PIPE,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            proc.stdin.write(prompt.encode());proc.stdin.close()
            last=time.monotonic()
            while proc.poll() is None:
                if stop.wait(.25):
                    return "Coding stopped. Any partial edits are preserved in the separate workspace."
                if time.monotonic()-last>60:
                    notify("The local coding job is still running. Your active studio is unchanged.")
                    last=time.monotonic()
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
    status=subprocess.run(["git","status","--short"],cwd=workspace,capture_output=True,text=True,check=True).stdout
    (run/"receipt.json").write_text(json.dumps({"exit_code":proc.returncode,"git_status":status,"workspace":str(workspace),"log":str(log),"model":model},indent=2))
    if proc.returncode:return "Local Codex stopped with an error. I preserved the log and any changes. No cloud fallback was used."
    summary=answer.read_text().strip() if answer.is_file() else ""
    return ("Coding task finished. "+("Changes are in the separate review workspace. " if status.strip() else "No file changes detected. ")+(summary[:2400] or "See the saved report."))
