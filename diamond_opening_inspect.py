"""Read-only source inspection for the producer-approved opening reorder.
No media alterations, network access, uploads or paid services."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import re
import subprocess
from datetime import datetime
from uuid import uuid4
from legacy_production_bridge import preflight,load_legacy,transcribe_clip
from jinxd_production import HOST_MEDIA_RELATIVE,approved_episode_opening,probe_video
from diamond_dialogue_polish import selected_roundtable
from project_manager import Project

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace",type=Path)
    args=parser.parse_args()
    project=Project.load(str(args.workspace.resolve()))
    config=preflight()
    library=Path(config["library"])
    host=library/HOST_MEDIA_RELATIVE
    opening=approved_episode_opening(host)
    roundtable=selected_roundtable(project)
    if not roundtable:raise SystemExit("The previously selected roundtable is not registered in this workspace.")
    output=project.root/"opening_inspections"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    output.mkdir(parents=True)
    runtime=load_legacy(Path(config["scripts"]),"studio_runtime")
    result={"source_clips":[],"music_candidates":[],"saved_dialogue":[]}
    ffmpeg=config["tools"]["ffmpeg"]
    for role,path in (("approved_opening",opening),("roundtable",roundtable)):
        info=probe_video(path)
        print("\n"+role+" · "+path.name+" · "+str(info["duration"])+" seconds",flush=True)
        row={"role":role,"path":str(path),**info}
        try:
            row["transcript"]=transcribe_clip(path,info,project.root/"auto_transcripts",config,runtime)
            for cue in row["transcript"]:
                print(f'{cue["start"]:.2f}–{cue["end"]:.2f} {cue["text"]}',flush=True)
        except Exception as exc:
            row["transcript_error"]=str(exc)[:400]
            print("Transcript inspection: "+row["transcript_error"],flush=True)
        # A timestamped contact sheet can identify the original advisory and
        # final camera position without changing either video.
        sheet=output/(role+"_contact.jpg")
        try:
            subprocess.run([ffmpeg,"-v","error","-nostdin","-i",str(path),"-vf","fps=2,scale=240:-2,tile=5x12:padding=3:margin=3","-frames:v","1","-n",str(sheet)],capture_output=True,text=True,check=True,timeout=90)
            row["contact_sheet"]=str(sheet)
        except Exception as exc:row["contact_error"]=str(exc)[:300]
        p=subprocess.run([ffmpeg,"-hide_banner","-nostats","-i",str(path),"-vf","select=gt(scene\\,0.25),showinfo","-an","-f","null","-"],capture_output=True,text=True,timeout=90)
        row["scene_changes_seconds"]=[float(x) for x in re.findall(r"pts_time:([0-9.]+)",p.stderr)]
        print("Scene changes: "+str(row["scene_changes_seconds"]),flush=True)
        result["source_clips"].append(row)
    # Find plausible original music-only assets; never assume a match.
    for path in library.rglob("*"):
        if path.is_file() and path.suffix.lower() in {".wav",".mp3",".m4a",".aac",".aif",".aiff",".flac"}:
            rel=str(path.relative_to(library))
            if re.search(r"music|instrumental|soundtrack|theme|underscore|score|audio.bed|intro.bed|bgm",rel,re.I) and not re.search(r"voice.sample|narration|voiceover",rel,re.I):
                result["music_candidates"].append(rel)
    print("\nOriginal music candidates:",flush=True)
    for path in result["music_candidates"][:40]:print(path,flush=True)
    print("\nSaved spoken dialogue (not tracker headings):",flush=True)
    for scene in project.scenes:
        for turn in scene.get("dialogue",[]):
            row={"scene":scene["id"],"speaker":turn["speaker"],"text":turn["text"]}
            result["saved_dialogue"].append(row)
            print(f'{row["scene"]} {row["speaker"]}: {row["text"]}',flush=True)
    report=output/"opening_inspection.json"
    report.write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print("\nINSPECTION REPORT: "+str(report),flush=True)

if __name__=="__main__":main()
