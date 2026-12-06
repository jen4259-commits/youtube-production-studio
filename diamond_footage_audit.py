"""Read-only audit of the latest private render and original local episode footage."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from collections import defaultdict
from project_manager import Project
from jinxd_production import probe_video

def merged_intervals(intervals, duration):
    result=[]
    for start,end in sorted((max(0,float(a)),min(duration,float(b))) for a,b in intervals):
        if end<=start:continue
        if result and start<=result[-1][1]+.001:
            result[-1][1]=max(result[-1][1],end)
        else:result.append([start,end])
    return result

def complement(intervals,duration):
    result=[];cursor=0.0
    for start,end in merged_intervals(intervals,duration):
        if start>cursor+.001:result.append([cursor,start])
        cursor=end
    if duration>cursor+.001:result.append([cursor,duration])
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace",type=Path)
    args=parser.parse_args()
    root=args.workspace.expanduser().resolve()
    project=Project.load(str(root))
    report=Path(project.case_info["latest_build_report"]).resolve()
    if not report.is_relative_to(root/"auto_builds"):raise ValueError("Unexpected report path.")
    data=json.loads(report.read_text())
    review=Project.load(str(report.parent/"review"))
    intervals=defaultdict(list);speech=defaultdict(list)
    for item in review.timeline:
        asset=review.get_asset_by_id(item.get("asset_id")) or {}
        if asset.get("type")!="video" or item.get("role")!="video":continue
        path=str(Path(asset["path"]).resolve())
        a=float(item.get("source_start",0));b=a+float(item["duration"])
        intervals[path].append((a,b))
        if not item.get("mute_source"):speech[path].append((a,b))
    raw_total=used_total=playback_total=0.0
    print("EPISODE FOOTAGE AUDIT — no render, no downloads, no changes")
    for media in data["media"]:
        path=str(Path(media["path"]).resolve())
        duration=probe_video(path)["duration"]
        used=sum(b-a for a,b in merged_intervals(intervals[path],duration))
        audible=sum(b-a for a,b in merged_intervals(speech[path],duration))
        unused=complement(intervals[path],duration)
        raw_total+=duration;used_total+=used;playback_total+=audible
        print(f'\n{Path(path).name}\n  Raw: {duration/60:.2f} min | used: {used/60:.2f} min | original audio playback: {audible/60:.2f} min')
        print(f'  Unused: {(duration-used)/60:.2f} min | transcript cues: {len(media.get("cues",[]))}')
        for a,b in sorted(unused,key=lambda x:x[1]-x[0],reverse=True)[:5]:
            print(f'  Unused source range: {a:.2f}–{b:.2f} s ({(b-a)/60:.2f} min)')
    print(f'\nTOTAL RAW: {raw_total/60:.2f} minutes')
    print(f'TOTAL UNIQUE SOURCE USED: {used_total/60:.2f} minutes')
    print(f'TOTAL ORIGINAL-AUDIO PLAYBACK: {playback_total/60:.2f} minutes')
    print(f'TOTAL UNUSED SOURCE: {(raw_total-used_total)/60:.2f} minutes')
    print(f'CURRENT REVIEW: {review.total_duration()/60:.2f} minutes')
    print("Unused footage is a candidate, not automatically relevant or publication-cleared.")
    print("Audit complete. Original files and private reviews unchanged.")

if __name__=="__main__":main()
