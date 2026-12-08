"""Connect the existing evidence-first edit to measured host dialogue.

This is a private editorial assembly, never an unattended release. Approved
reference stills are temporary visual stand-ins for missing animated shots;
they are explicitly flagged and cannot establish a completed episode.
"""
from __future__ import annotations
import copy
import json
import math
import os
from pathlib import Path
import shutil

from crushd_cue_timing import bind_scene_timing
from crushd_animation_handoff import digest as file_hash, documentary_shot_requested
from production_fulfillment import voice_parts, probe
from crushd_wardrobe import verify_set
from subtitles import build_subtitles, parse_srt, format_time

HOSTS={"karma","anon","justice"}

def scene_anchors(scenes, sources, evidence_urls, *, evidence_windows=None):
    """Place new evidence-led dialogue at exact clip boundaries; legacy drafts retain their older routing."""
    urls={s["id"]:s["url"] for s in sources}
    anchors={}
    for scene in scenes:
        cited={urls[i] for i in scene.get("source_ids",[]) if i in urls}
        if not cited or any(i not in urls for i in scene.get("source_ids",[])):
            continue
        kind=scene.get("section_type")
        if kind=="why_watch_hook":
            index=0
        elif kind=="closing_resources":
            index=len(evidence_urls)
        elif "evidence_anchor" in (scene.get("direction") or {}):
            from crushd_evidence_flow import anchor_index
            anchor=scene["direction"]["evidence_anchor"]
            if not isinstance(anchor,dict):continue
            index=anchor_index(anchor,evidence_windows or [])
            if index is None:continue
            # An explicit clip context is not proof of a claim; independent
            # review is still mandatory for the exact spoken dialogue.
        else:
            index=next((i for i,url in enumerate(evidence_urls) if url and url in cited),None)
            # Documentary commentary about records not shown as video is kept
            # separate from the recordings, not falsely attributed to a clip.
            if index is None:index=len(evidence_urls)
        anchors.setdefault(index,[]).append(scene)
    return anchors

def build(project, config, source_edit, parts, work, progress=print, *, render_allowed=True, records=(), allow_storyboard_render=False):
    from project_manager import Project
    from diamond_private_assembly import assemble
    from jinxd_production import HOST_MEDIA_RELATIVE
    from delivery_tools import media_info
    from production_validation import inspect_master

    root=Path(work)
    report={"status":"incomplete","errors":[],"scenes":[],"omitted_scene_ids":[],
            "private_only":True,"publication_approved":False}
    source=Path(source_edit["project"])
    if not source.is_relative_to(root):
        raise ValueError("Source edit is not part of this build")
    base,receipt=assemble(source,project.root,Path(config["library"])/HOST_MEDIA_RELATIVE,
                          root/"evidence_assembly")
    report["evidence_assembly"]=receipt
    report["illustrations"]=[]
    report["opening_seconds"]=receipt["opening_seconds"]
    report["evidence_playback_seconds"]=receipt["source_seconds"]
    selected=(project.case_info.get("wardrobe") or {}).get("selected_set")
    # Wardrobe is needed only for actual on-camera performance, never voiceover.
    if allow_storyboard_render:
        if not selected:
            report["errors"].append("Approved host reference set missing; evidence edit saved.")
            return report
        verify_set(selected)
    expected=voice_parts(project)
    by_scene={}
    seen=set()
    for p in parts:
        k=(p["scene_id"],p["turn"],p["part"],p["speaker"])
        if k in seen or expected.get(k)!=p["script_sha256"] or p["speaker"] not in HOSTS:
            raise ValueError("Duplicate or mismatched voice part")
        seen.add(k)
        duration=float(p["duration"])
        if not math.isfinite(duration) or duration<=0 or abs(probe(p["path"],"audio")-duration)>.05:
            raise ValueError("Invalid voice duration")
        by_scene.setdefault(p["scene_id"],[]).append(p)
    if set(expected)!=seen:
        raise ValueError("Missing exact voice parts")
    evidence=[i for i in base.timeline if i.get("role")=="video" and i.get("mute_source") is False]
    if not evidence:
        raise ValueError("No source evidence in approved assembly")
    evidence_urls=[base.get_asset_by_id(i["asset_id"]).get("source_url","") for i in evidence]
    evidence_windows=[{"source_url":url,"source_sha256":base.get_asset_by_id(item["asset_id"]).get("sha256"),
                       "source_start":item["source_start"],"duration":item["duration"]}
                      for url,item in zip(evidence_urls,evidence)]
    anchors=scene_anchors(project.scenes,project.sources,evidence_urls,evidence_windows=evidence_windows)
    included={s["id"] for group in anchors.values() for s in group}
    report["omitted_scene_ids"]=[s["id"] for s in project.scenes if s["id"] not in included]
    report["evidence_flow_bindings"]=[{"scene_id":s["id"],"before_cut_index":n,"evidence_anchor":(s.get("direction") or {}).get("evidence_anchor")}
                                      for n,group in sorted(anchors.items()) for s in group]
    if any(s.get("direction",{}).get("evidence_anchor") and s["id"] not in included for s in project.scenes):
        report["errors"].append("Evidence anchor changed or could not be matched. No arbitrary commentary placement; private assembly held.")
        return report
    draft=Project(base.name+"_directed",str(root/"review"),assets=copy.deepcopy(base.assets),
                  case_info=copy.deepcopy(base.case_info),sources=copy.deepcopy(project.sources),
                  scenes=copy.deepcopy(project.scenes),script=project.script,
                  target_duration=project.target_duration)
    draft.case_info.update(private_review_only=True,publication_hold=True,publication_approved=False,
                           partial_private_review=True,host_reference_standins=allow_storyboard_render,
                           captions_reviewed=False,finalized=False)
    base_srt=base.root/"captions.srt"
    original_cues=parse_srt(base_srt.read_text()) if base_srt.is_file() and base_srt.stat().st_size else []
    captions=[];host_captions=[];cursor=0.;index=0;placed=set();timings=[];references={}
    report["voiceover_visual_gaps"]=[]
    report["voiceover_visuals"]=[]
    used_broll=set()
    pacing_resets=[]
    next_reset=480.
    def voiceover_visual(scene,p,duration):
        # Prefer existing topic-matched B-roll, not a frozen speaker.
        # Never loop a short clip or invent an evidentiary visual.
        from jinxd_production import BROLL_RELATIVE, _match_scene_broll, _scene_text, probe_video
        from moviepy.video.io.ffmpeg_reader import ffmpeg_parse_infos
        try:
            match=_match_scene_broll(_scene_text(scene,project.case_info),Path(config["library"])/BROLL_RELATIVE,len(report["voiceover_visuals"]))
            if match and match["path"] not in used_broll:
                path=match["path"]
                length=min(float(probe_video(path)["duration"]),float(ffmpeg_parse_infos(path)["duration"]))
                if length>=duration:
                    asset=draft.add_asset("video",path,duration=length,rights_status="unverified",copy_to_project=False,
                        rights_notes="Topic-matched illustrative B-roll; not actual case footage; private review required.")
                    asset["sha256"]=file_hash(path)
                    used_broll.add(path)
                    return {"asset_id":asset["id"],"hud":{"title":"ILLUSTRATIVE B-ROLL","text":"Host commentary · "+p["speaker"].title()}}
        except (OSError,ValueError,KeyError,RuntimeError) as exc:
            report["errors"].append("Voiceover B-roll unavailable: "+str(exc)[:200])
        # No invented images or unlabeled evidence. A missing visual is an
        # editable gap, not permission to render a full episode with filler.
        return None
    def host_scene(scene):
        nonlocal cursor,next_reset
        rows=sorted(by_scene.get(scene["id"],[]),key=lambda p:(p["turn"],p["part"]))
        if not rows:
            report["omitted_scene_ids"].append(scene["id"])
            return
        timing=bind_scene_timing(scene,rows,cursor)
        timings.append(timing)
        if cursor>=next_reset and scene.get("direction",{}).get("evidence_anchor"):
            pacing_resets.append({"scene_id":scene["id"],"timeline_seconds":cursor,"kind":"natural_evidence_to_host_boundary","source_audio_interrupted":False,"visual_change_review_required":True})
            while next_reset<=cursor:next_reset+=480.
        # Only one brief, explicitly directed, source-linked illustration per
        # scene. A failed or unsupported illustration retains the host still.
        from crushd_illustration_fallback import choose,generate
        illustration_request=choose(scene,project.sources,records,evidence_urls,rows)
        illustration_asset=None
        if illustration_request and render_allowed:
            try:
                result=generate(root,str(project.case_info.get("episode") or project.name),illustration_request)
                illustration_asset=draft.add_asset("video",result["output"],duration=result["measured_duration"],
                    source_url=result["source_url"],rights_status="owned",copy_to_project=False,
                    rights_notes="Generated neutral illustration; not actual footage or verified event reconstruction.")
                illustration_asset.update(sha256=result["sha256"],never_primary_evidence=True)
                report["illustrations"].append(result)
            except Exception as exc:
                report["errors"].append("Illustration deferred: "+str(exc)[:250])
        for p in rows:
            role=p["speaker"]
            if allow_storyboard_render and role not in references:
                ref=selected["assets"][role]
                path=Path(ref["path"])
                if path.suffix.lower() not in {".png",".jpg",".jpeg",".webp"}:
                    raise ValueError("Approved still reference required for private storyboard")
                asset=draft.add_asset("image",str(path),rights_status="owned",copy_to_project=False,
                                      rights_notes="Temporary approved character reference, not a completed performance")
                asset["sha256"]=ref["sha256"];references[role]=asset["id"]
            duration=float(p["duration"])
            a=draft.add_asset("audio",p["path"],duration=duration,rights_status="owned",
                              speaker_role=role,copy_to_project=False)
            a["sha256"]=file_hash(p["path"])
            use_illustration=bool(illustration_asset and
                (p["turn"],p["part"])==(illustration_request["turn"],illustration_request["part"]))
            visual={"role":"video","scene_id":scene["id"],
                "start":cursor,"duration":duration,"source_start":0,"mute_source":True}
            if allow_storyboard_render:
                visual.update(asset_id=references[role],
                    hud={"title":"HOST ANIMATION PENDING","text":"Private dialogue review · "+role.title()})
            elif not use_illustration:
                match=voiceover_visual(scene,p,duration)
                if match:
                    visual.update(match,voiceover_visual=True)
                    report["voiceover_visuals"].append({"scene_id":scene["id"],"turn":p["turn"],"part":p["part"],"kind":"illustrative_broll"})
                else:
                    visual.update(role="placeholder",voiceover_visual_gap=True,hud={"title":"VOICEOVER VISUAL REQUIRED","text":"Private editable gap"})
                    report["voiceover_visual_gaps"].append({"scene_id":scene["id"],"turn":p["turn"],"part":p["part"]})
            visual["animation_requested"]=documentary_shot_requested(scene,duration)
            if use_illustration:
                visual.update(asset_id=illustration_asset["id"],illustration_only=True,
                              never_primary_evidence=True)
                visual.pop("hud",None)  # The label is already burned into every frame.
                visual["animation_requested"]=False
            draft.timeline.append(visual)
            draft.timeline.append({"asset_id":a["id"],"role":"narration","scene_id":scene["id"],
                "start":cursor,"duration":duration,"source_start":0,"speaker_role":role,
                "turn_number":p["turn"],"part_number":p["part"],"script_sha256":p["script_sha256"]})
            host_captions.append({"timeline_start":cursor,"duration":duration,
                                 "dialogue":[{"speaker":role,"text":p["text"]}]})
            cursor+=duration
        placed.add(scene["id"])
        report["scenes"].append({"scene_id":scene["id"],"title":scene["title"],
                                  "measured_narration":timing["voice_end"]-timing["start"],
                                  "animation":"optional"})
    def insert_at(n):
        for scene in anchors.get(n,[]):
            if scene["id"] not in placed:host_scene(scene)
    for i,item in enumerate(base.timeline):
        # First item is immutable opening. Other interstitial is approved outro.
        if item.get("role")=="video" and item.get("mute_source") is False:
            insert_at(index);index+=1
        elif i>0 and index==len(evidence):
            insert_at(index)
        a=float(item["start"]);b=a+float(item["duration"])
        draft.timeline.append(dict(item,start=cursor))
        for cue in original_cues:
            # Preserve source caption text and timing relative to source cut.
            left=max(a,cue["start"]);right=min(b,cue["end"])
            if right-left>.001:
                captions.append({"start":cursor+left-a,"end":cursor+right-a,"text":cue["text"]})
        cursor+=b-a
    insert_at(len(evidence))
    if host_captions:
        tmp=root/"host_captions";tmp.mkdir()
        build_subtitles(host_captions,str(tmp))
        captions+=parse_srt((tmp/"captions.srt").read_text())
    ordered=sorted(captions,key=lambda c:(c["start"],c["end"]))
    srt="".join(f"{i}\n{format_time(c['start'])} --> {format_time(c['end'])}\n{c['text']}\n\n" for i,c in enumerate(ordered,1))
    if not srt:raise ValueError("No source or host captions were assembled.")
    parse_srt(srt)
    (draft.root/"captions.srt").write_text(srt,encoding="utf-8")
    draft.save()
    (root/"measured_show_cues.json").write_text(json.dumps({"private_only":True,"scenes":timings},indent=2))
    report["project"]=str(draft.root)
    report["status"]="source_first_private_edit_ready"
    report["timeline_seconds"]=draft.total_duration()
    if allow_storyboard_render:
        report["errors"].append("Approved stills are temporary private stand-ins; not speaking footage.")
    report["errors"].append("Source verification, editorial review and complete captions remain required.")
    report["errors"].append("Opening/outro captions are not independently verified.")
    report["pacing_resets"]=pacing_resets
    report["runtime_target"]={"target_seconds":1800,"measured_edit_seconds":draft.total_duration(),"minimum_exception_seconds":1560,"exception_requires_editorial_review":draft.total_duration()<1800}
    if draft.total_duration()<1560:
        report["errors"].append("Below 26-minute exception floor; acquire substantive material or combine complementary stories, never pad.")
    elif draft.total_duration()<1800:
        report["errors"].append("Under 30-minute target; requires explicit editorial runtime exception.")
    shared=os.environ.get("CRUSH3D_SHARED_ROOT")
    if shared:
        from crushd_animation_return import assemble as import_animation
        try:
            imported=import_animation(draft.root,shared,root/"animated_review")
            report["animation_return"]=imported
            if imported.get("placed"):
                draft=Project.load(imported["project"])
        except Exception as exc:
            report["errors"].append("Animation return: "+str(exc)[:300])
    # Save the editable sequence first. Missing animation must not stop a
    # private evidence-first rough cut, but it must remain clearly labeled.
    remaining=sum(1 for item in draft.timeline if item.get("hud",{}).get("title")=="HOST ANIMATION PENDING")
    report["pending_host_visuals"]=remaining
    report["project"]=str(draft.root)
    if not placed:
        progress("Source-first evidence edit saved; no sourced host bridges available.")
        return report
    if not render_allowed:
        report["errors"].append("Live source recheck requires review; editable sequence preserved without rendering stale dialogue.")
        return report
    if any(item.get("voiceover_visual_gap") for item in draft.timeline):
        report["status"]="voiceover_visuals_required"
        report["errors"].append("Source-linked visuals or appropriate B-roll needed for uncovered voiceover windows; animation is not required.")
        progress("Editable documentary saved; narration visual gaps require review.")
        return report
    if remaining and not allow_storyboard_render:
        report["status"]="awaiting_reviewed_host_animation"
        report["errors"].append("Speaking animation incomplete: editable timeline saved. No full video rendered with frozen host faces.")
        progress(f"Awaiting {remaining} speaking shots; resume the saved edit after animation review.")
        return report
    if remaining:
        progress("Explicit storyboard-only render; frozen host references are not speaking footage.")
    if shutil.disk_usage(root).free<18_000_000_000:
        report["errors"].append("18 GB reserve required for full private render.")
        return report
    from render import render_project
    output=root/"PRIVATE_SOURCE_FIRST_REVIEW.mp4"
    render_project(draft,str(output),width=960,height=540,fps=24)
    report.update(output=str(output),measured_media=media_info(output),
                  render_validation=inspect_master(output,draft.total_duration(),
                                                  notice_seconds=receipt["opening_seconds"]),
                  status="source_first_private_review_rendered")
    from crushd_caption_qc import verify as verify_captions
    try:
        report["caption_visibility"]=verify_captions(output,draft.root/"captions.srt",960,540,
                                                      notice_end=receipt["opening_seconds"])
    except Exception as exc:
        report["caption_visibility"]={"status":"caption_visibility_hold","error":str(exc)[:250]}
    if report["caption_visibility"]["status"]!="sampled_visible":
        report["status"]="caption_visibility_hold"
        report["errors"].append("Burned captions failed decoded-frame visibility check. Private render held.")
        return report
    from crushd_private_finishing import private_package
    try:
        report["finishing"]=private_package(draft,output,report["render_validation"],root/"finishing")
    except Exception as exc:
        report["errors"].append("Private finishing package: "+str(exc)[:500])
    return report
