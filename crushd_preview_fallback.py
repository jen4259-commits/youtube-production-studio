"""Bounded technical fallback for private previews. Never relax integrity checks."""
from pathlib import Path
import json
import shutil

PROFILES=((960,540,24),(640,360,24))

def render_with_fallback(project,destination,render,probe,free_bytes=None):
    destination=Path(destination)
    free_bytes=free_bytes or (lambda:shutil.disk_usage(destination).free)
    attempts=[]
    ledger=destination/"render_attempts.json"
    def record():
        ledger.write_text(json.dumps({"publication_approved":False,"attempts":attempts},indent=2),encoding="utf-8")
    for index,(width,height,fps) in enumerate(PROFILES):
        if free_bytes()<15_000_000_000:
            raise RuntimeError("15 GB disk reserve; no further render attempts.")
        suffix="" if index==0 else "_FALLBACK_360P"
        output=destination/("CINEMATIC_PREVIEW"+suffix+"_NOT_FOR_PUBLICATION.mp4")
        if output.exists():raise FileExistsError(str(output))
        attempt={"output":str(output),"width":width,"height":height,"fps":fps,"status":"started"}
        attempts.append(attempt);record()
        try:
            render(project,str(output),width=width,height=height,fps=fps)
        except (OSError,MemoryError) as exc:
            attempt.update(status="technical_failure",error=type(exc).__name__,detail=str(exc)[:1000]);record()
            if isinstance(exc,(FileNotFoundError,PermissionError)) or index==len(PROFILES)-1:raise
            print("Technical render failure; trying one reduced-resolution private preview.",flush=True)
            continue
        # Validation failures are not bypassed by switching profiles.
        try:
            measured=probe(output)
            if (not measured["has_audio"] or abs(measured["duration"]-project.total_duration())>1
                or measured["width"]!=width or measured["height"]!=height):
                raise ValueError("Preview duration, dimensions or audio stream validation failed.")
        except Exception as exc:
            attempt.update(status="validation_failed",error=type(exc).__name__,detail=str(exc)[:1000]);record()
            raise
        attempt["status"]="validated";record()
        return output,measured,attempts
    raise RuntimeError("No validated preview.")
