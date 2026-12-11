"""Private retention measurement, never fabricated audience analytics.

Use a measured edit map and optional YouTube Analytics API report JSON
for the SAME published edit. No network, credentials, or automatic edits.
"""
from __future__ import annotations
import argparse,json,math
from pathlib import Path

def timeline_map(project):
    scenes={s["id"]:s for s in project.scenes}
    assets={a["id"]:a for a in project.assets}
    rows=[]
    for item in sorted(project.timeline,key=lambda r:float(r["start"])):
        role=item.get("role")
        if role not in {"video","production_interstitial","placeholder"}:continue
        start=float(item["start"]);end=start+float(item["duration"])
        if not math.isfinite(start+end) or start<0 or end<=start:raise ValueError("Invalid timeline interval")
        scene=scenes.get(item.get("scene_id"),{})
        asset=assets.get(item.get("asset_id"),{})
        kind=scene.get("section_type") or ("source_evidence" if role=="video" and item.get("mute_source") is False else "production_interstitial" if role=="production_interstitial" else "visual_gap")
        visual=("illustration" if item.get("illustration_only") else "visual_gap" if role=="placeholder" else
                "original_candidate" if kind=="source_evidence" else "signature_or_outro" if role=="production_interstitial" else
                "host_standin" if item.get("hud",{}).get("title")=="HOST ANIMATION PENDING" else "broll_or_host")
        rows.append({"start":start,"end":end,"scene_id":scene.get("id"),"kind":kind,
                     "title":scene.get("title",""),"visual":visual,"source_url":asset.get("source_url",""),
                     "asset_id":item.get("asset_id")})
    hooks=[r for r in rows if r["kind"]=="why_watch_hook"]
    hook_start=min((r["start"] for r in hooks),default=None)
    hook_seconds=sum(r["end"]-r["start"] for r in hooks)
    first=[r for r in rows if r["start"]<30 and r["end"]>0]
    runs=[]
    for r in rows:
        if runs and runs[-1]["visual"]==r["visual"] and runs[-1]["asset_id"]==r["asset_id"] and abs(runs[-1]["end"]-r["start"])<.01:
            runs[-1]["end"]=r["end"]
        else:runs.append(dict(r))
    return {"duration_seconds":float(project.total_duration()),"rows":rows,"first_30_seconds":first,
            "hook":{"start_seconds":hook_start,"measured_seconds":hook_seconds,
                    "timing_candidate":hook_start is not None and 28<=hook_seconds<=32,
                    "begins_in_first_30":hook_start is not None and hook_start<30,
                    "title_thumbnail_promise_review_required":True},
            "long_visual_runs":[r for r in runs if r["end"]-r["start"]>=480],
            "visual_run_review_note":"Long uninterrupted original evidence may be appropriate; do not automatically cut testimony.",
            "audience_data":"not_imported","publication_approved":False}

def analyze(edit,report):
    # Native API columns are elapsedVideoTimeRatio, audienceWatchRatio,
    # and optionally relativeRetentionPerformance. Ratios can exceed 1 for
    # rewatches; relative performance is bounded 0..1.
    names=[c["name"] for c in report["columnHeaders"]]
    x=names.index("elapsedVideoTimeRatio");y=names.index("audienceWatchRatio")
    rel=names.index("relativeRetentionPerformance") if "relativeRetentionPerformance" in names else None
    length=float(edit["duration_seconds"])
    if not math.isfinite(length) or length<=0:raise ValueError("Invalid edit duration")
    points=[]
    for row in report.get("rows",[]):
        pos=float(row[x]);ratio=float(row[y]);relative=float(row[rel]) if rel is not None else None
        if not math.isfinite(pos+ratio) or not 0<pos<=1 or ratio<0 or (relative is not None and (not math.isfinite(relative) or not 0<=relative<=1)):
            raise ValueError("Invalid retention point")
        t=pos*length
        points.append({"ratio":pos,"seconds":t,"watch_ratio":ratio,"relative_performance":relative,
                       "timeline_items":[r for r in edit["rows"] if r["start"]<t and r["end"]>max(0,t-length/100)]})
    points.sort(key=lambda p:p["ratio"])
    if not points or len({p["ratio"] for p in points})!=len(points):raise ValueError("Missing or duplicate retention points")
    changes=[]
    for a,b in zip(points,points[1:]):
        delta=b["watch_ratio"]-a["watch_ratio"]
        changes.append({"from_seconds":a["seconds"],"to_seconds":b["seconds"],"change_percentage_points":round(delta*100,3),"timeline_items":b["timeline_items"]})
    near=min(points,key=lambda p:abs(p["seconds"]-30))
    return {"status":"imported_unverified_video_identity","duration_seconds":length,
            "first_30_nearest_bucket":near,"relative_performance_available":rel is not None,
            "largest_drop_candidates":sorted((r for r in changes if r["change_percentage_points"]<0),key=lambda r:r["change_percentage_points"])[:10],
            "largest_rise_candidates":sorted((r for r in changes if r["change_percentage_points"]>0),key=lambda r:-r["change_percentage_points"])[:10],
            "points":points,"limitations":["Confirm the report belongs to the exact published edit and date range. API buckets are approximate, not exact 30-second measurements.","Dips and rises are review leads, not proven causes. Replays may indicate confusion.","Never revise evidence or editorial findings to improve retention."],"publication_approved":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("edit_map",type=Path);p.add_argument("analytics_json",type=Path)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    result=analyze(json.loads(args.edit_map.read_text()),json.loads(args.analytics_json.read_text()))
    with args.output.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,ensure_ascii=False)
    print(args.output)
if __name__=="__main__":main()
