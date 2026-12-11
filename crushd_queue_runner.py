"""Run one private assignment from the durable operations queue.

The existing batch runner owns the actual production lock and private
workspace. A failed or interrupted run is held; no automatic retry.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess
import sys
from crushd_operations_queue import Queue,default_path
from crushd_assignments import resolve,batch_arguments,REPO_ROOT

def run_once(queue,*,kind=None):
    job=queue.claim(lease_seconds=600,kind=kind)
    if not job:return {"status":"idle_or_paused"}
    result={"job_id":job["id"],"publication_approved":False}
    child=None
    try:
        p=job["payload"]
        if job["kind"]=="correction_review":
            from crushd_editorial_triage import execute
            result.update(execute(p,heartbeat=lambda:queue.heartbeat(job["id"],job["lease"],600)))
            queue.finish(job["id"],job["lease"],result,complete=True)
            return result
        if job["kind"]=="editorial_continuation":
            from crushd_editorial_handoff import continuation_args
            args=continuation_args(p)
        elif job["kind"]=="fresh_assignment":
            from jinxd_production import default_library_root
            a=resolve(p["episode"],default_library_root())
            args=batch_arguments(a,p["case"],p.get("plan_only") is True)
        else:raise ValueError("No tested executor registered for this operation.")
        log=queue.path.parent/(job["id"]+".log")
        with log.open("x",encoding="utf-8") as f:
            child=subprocess.Popen([sys.executable,str(REPO_ROOT/"diamond_batch_production.py"),*args],
                                   cwd=REPO_ROOT,stdout=f,stderr=subprocess.STDOUT)
            while True:
                try:
                    code=child.wait(timeout=60)
                    break
                except subprocess.TimeoutExpired:
                    queue.heartbeat(job["id"],job["lease"],600)
        result.update(returncode=code,log=str(log),status="private_batch_completed" if code==0 else "held_for_review")
        queue.finish(job["id"],job["lease"],result,complete=code==0)
    except BaseException as exc:
        if child is not None and child.poll() is None:
            child.terminate()
            try:child.wait(timeout=20)
            except subprocess.TimeoutExpired:
                child.kill();child.wait()
        result.update(status="held_for_review",error=str(exc)[:300])
        try:queue.finish(job["id"],job["lease"],result)
        except ValueError:pass
        if isinstance(exc,(KeyboardInterrupt,SystemExit)):raise
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",type=Path,default=default_path())
    sub=parser.add_subparsers(dest="cmd",required=True)
    p=sub.add_parser("enqueue")
    p.add_argument("episode");p.add_argument("--case",required=True)
    p.add_argument("--plan-only",action="store_true")
    p.add_argument("--priority",type=int,default=0)
    for cmd in ("status","run","pause","resume"):sub.add_parser(cmd)
    a=parser.parse_args()
    q=Queue(a.db)
    try:
        if a.cmd=="enqueue":
            from jinxd_production import default_library_root
            selected=resolve(a.episode,default_library_root())
            batch_arguments(selected,a.case,a.plan_only)
            result={"job_id":q.enqueue("fresh_assignment",{"episode":selected["episode"],
                     "case":a.case.strip(),"plan_only":a.plan_only},a.priority),"publication_approved":False}
        elif a.cmd=="run":result=run_once(q)
        elif a.cmd in {"pause","resume"}:
            q.pause(a.cmd=="pause");result=q.status()
        else:result=q.status()
        print(json.dumps(result,indent=2,default=str))
    finally:q.close()
if __name__=="__main__":main()
