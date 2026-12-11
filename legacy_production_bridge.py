"""Connect the original V13.5/13.6 acquisition and local voice tools to the current editor.

A research cut is private, separate from the release project, and never a
verified final master. Original media, scripts and published masters are not
overwritten. No cloud AI, paid TTS, uploads or cleanup are invoked here.
"""
from __future__ import annotations
import argparse
import asyncio
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from datetime import datetime
from urllib.parse import urlsplit, urldefrag
from uuid import uuid4

from project_manager import Project
from jinxd_production import default_library_root, HOST_MEDIA_RELATIVE, probe_video, select_outro, CLOSING_CLIPS, approved_episode_opening, APPROVED_EPISODE_OPENING_ID
from source_research import SourceResearchEngine
from evidence_discovery import search_evidence, evidence_kind, VIDEO_SEARCH_SUFFIXES
from production_fulfillment import digest, probe, write_report
from narration import split_tts_text
from subtitles import build_subtitles
from jinxd_production import _episode_number

REQUIRED = ("studio_runtime.py", "jinxd_construction_agent_v13_hardened.py", "runway_narration.py", "faster_whisper_runner.py")
VIDEO_SUFFIXES = (".mp4", ".mov", ".webm", ".mkv", ".m4v")
MAX_BYTES = 512 * 1024 * 1024
STOP = set("about after again against also another before between could during every first from have here into just like more most other over same some story than that their them then there these they this those through time today under very want were what when where which while will with would your police video footage court case record records reported report says source investigation documentary".split())

def save_json(path, data):
    path = Path(path)
    tmp = path.with_name(path.name + ".pending-" + uuid4().hex[:8])
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    tmp.replace(path)

def file_hash(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def scripts_dir():
    configured = os.getenv("JINXD_LEGACY_SCRIPTS","").strip()
    choices = ([Path(configured).expanduser()] if configured else []) + [
        Path(__file__).resolve().parent/"legacy_runtime",
        default_library_root()/"04_Scripts_Assemblers_And_Workflows",
        Path.home()/"Desktop"/"JiN-Xd_Production_Library"/"04_Scripts_Assemblers_And_Workflows",
    ]
    for folder in choices:
        if all((folder/name).is_file() for name in REQUIRED):
            return folder.resolve()
    raise FileNotFoundError("Original V13.6 runtime files were not found. Set JINXD_LEGACY_SCRIPTS to 04_Scripts_Assemblers_And_Workflows or install the recovered legacy_runtime bundle.")

def load_legacy(folder, name):
    # Only explicitly resolved local, user-owned production modules are loaded.
    path=Path(folder)/(name+".py")
    previous=sys.modules.get(name)
    if previous is not None:
        if Path(previous.__file__).resolve()!=path.resolve():
            raise RuntimeError("Legacy module name collision: "+name)
        return previous
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(name,None)
        raise
    return module

def preflight():
    folder=scripts_dir()
    root=default_library_root().resolve()
    tools={name:shutil.which(name) for name in ("yt-dlp","ffmpeg","ffprobe")}
    host=root/HOST_MEDIA_RELATIVE
    runtime=Path.home()/"Library"/"Application Support"/"JiN-Xd Studio"
    voice_python=runtime/"voice"/"bin"/"python"
    whisper_python=Path(os.getenv("JINXD_FASTER_WHISPER_PYTHON",str(runtime/"whisper"/"bin"/"python"))).expanduser()
    # APPROVED_CAST_LOCK_V1
    from crushd_voice_identity import load_role
    samples={}
    voice_errors={}
    for role in ("karma","anon","justice"):
        try: samples[role]=load_role(role)[0]
        except (OSError,ValueError,KeyError,TypeError) as exc:voice_errors[role]=str(exc)
    justice_error=voice_errors.get("justice")
    return {"scripts":str(folder),"library":str(root),"tools":tools,
            "justice_voice_reference_error":justice_error,
            "voice_python":str(voice_python),"voice_runtime_present":voice_python.is_file(),
            "whisper_python":str(whisper_python),"whisper_runtime_present":whisper_python.is_file(),
            "host_media_present":host.is_dir(),
            "voice_samples":{role:str(path) for role,path in samples.items()},
            "voice_samples_present":{role:role in samples for role in ("karma","anon","justice")},
            "free_disk_gb":round(shutil.disk_usage(folder).free/1e9,2),
            "legacy_sha256":{name:file_hash(folder/name) for name in REQUIRED},
            "publication":"disabled","paid_services":"disabled"}

def tokens(text):
    return {w for w in re.findall(r"[a-z0-9]+",str(text).casefold()) if len(w)>=4 and w not in STOP}

def subject_name(project):
    name=str(project.case_info.get("case_name") or project.case_info.get("episode_name") or project.name)
    return re.sub(r"\s*[—–-]\s*recent case coverage\s*$","",name,flags=re.I).strip()

def relevant_title(subject,title):
    from google_query import concepts
    wanted=concepts(subject)
    actual=concepts(title)
    return bool(wanted and len(wanted & actual)>=min(2,len(wanted))
                and not re.search(r"\b(?:compilation|reaction|reacts|podcast|commentary|guide to|how to)\b",title,re.I))

def safe_public_url(engine,url):
    engine._validate_public_url(url)
    return url

def discovery(project, agent, source_engine, progress):
    subject=subject_name(project)
    leads={}
    records=[]
    fresh=project.case_info.get("fresh_assignment") is True or (project.case_info.get("local_first_batch") is True and not project.case_info.get("local_only"))
    from crushd_source_freshness import text_hash
    from crushd_research_profiles import select_profile,video_suffixes
    profile=select_profile(subject,project.case_info.get("catalog_episode_id",""))
    from crushd_case_scope import scope_for,matches_scope,authority_matches
    scope=scope_for(subject,project.case_info.get("catalog_episode_id",""))
    if fresh and scope:
        known_urls={r["url"] for r in project.sources}
        for url in list(scope["seeds"])+list(scope.get("authority_seeds",{})):
            if url not in known_urls:
                authority=url in scope.get("authority_seeds",{})
                project.add_source(url,url,notes="Jurisdiction-specific legal or policy lead; verify applicable version and interpretation." if authority else "Incident-specific public reporting lead; verify retrieved text and media rights.")
    project.case_info["research_profile"]=profile
    progress("Research profiles: "+", ".join(profile["profiles"]))
    def add(url,title,parent="",direct=False,lane="source_page",metadata=None):
        # Same-page navigation anchors are not separate downloadable recordings.
        if not url: return
        url, fragment = urldefrag(url)
        if fragment and parent and url == urldefrag(parent)[0]: return
        if url in leads: return
        # Archive collection/navigation pages are not item recordings.
        # Item metadata supplies direct downloadable file URLs instead.
        parsed=urlsplit(url)
        if parsed.hostname in {"archive.org","www.archive.org"} and not parsed.path.startswith("/download/"):
            return
        try: safe_public_url(source_engine,url)
        except Exception: return
        leads[url]={"url":url,"title":title,"parent_source":parent,"direct":direct,
                    "discovery_lane":lane,"case_match_reviewed":False,"rights_reviewed":False,
                    "source_metadata":{k:v for k,v in (metadata or {}).items() if k.startswith("reported_") or k in {"collection_id","collection_url","metadata_api"}}}
    if fresh and scope:
        for url,title in scope.get("video_leads",()):
            add(url,title,lane="case_specific_exhibit_lead")
    # Search additional public registries for the selected case, not the
    # general keyword slate. Keep only explicit title matches as unverified leads.
    progress("Searching public records and media registries for "+subject)
    try:
        research_query=(subject+" "+scope["incident"]) if fresh and scope else subject
        report=asyncio.run(search_evidence(source_engine,research_query,expanded=True,rows=3,progress=progress,legal=fresh,profile=profile))
        for name,error in report.provider_errors.items():
            progress("Research provider "+name+": "+str(error)[:150])
        known={x["url"] for x in project.sources}
        for item in report.sources:
            if item.url in known:
                source=next(v for v in project.sources if v["url"]==item.url)
            else:
                if not relevant_title(subject,item.title):continue
                source=project.add_source(title=item.title,url=item.url,publisher=item.publisher,
                    source_type=item.source_type,notes="Automatically discovered case lead; verify incident and rights.")
            source["media_candidates"]=list(dict.fromkeys(source.get("media_candidates",[])+item.metadata.get("media_candidates",[])))
            source["discovery_lanes"]=item.metadata.get("discovery_lanes",[])
            source["evidence_kind"]=evidence_kind(item)
            source["public_metadata"]={k:v for k,v in item.metadata.items() if k.startswith("reported_") or k in {"collection_id","collection_url","metadata_api"}}
            known.add(item.url)
    except Exception as exc:
        progress("Additional registry search unavailable; continuing with other providers: "+str(exc)[:180])
    for source in project.sources:
        url=source["url"]
        candidates=list(source.get("media_candidates",[]))
        metadata=dict(source.get("public_metadata",{}))
        try:
            fetched=source_engine.fetch(url,force=True) if fresh else source_engine.fetch(url)
            # A tracker link is a navigation lead, not a case identity check.
            from diamond_case_inputs import case_match
            if fresh and not (case_match(subject,fetched.title) or case_match(subject,fetched.content) or relevant_title(subject,fetched.title) or (scope and matches_scope(scope,fetched.title,fetched.content)) or authority_matches(scope,url,fetched.title,fetched.content)):
                progress("Unconfirmed case identity; keep link in inventory only: "+url[:180])
                continue
            if fetched.title and fetched.title!=url:
                source["title"]=fetched.title
            if authority_matches(scope,url,fetched.title,fetched.content):
                candidates=[]
            else:
                candidates += fetched.metadata.get("media_candidates",[])
            metadata.update(fetched.metadata)
            source["media_candidates"]=list(dict.fromkeys(candidates))
            # Some publishers host the original recording on its own explicitly
            # labeled raw-video page, without an exposed direct media URL.
            # Retain it as a bounded, unverified acquisition candidate only.
            from crushd_evidence_priority import raw_recording_label
            if fresh and raw_recording_label(fetched.title) and not any(
                urlsplit(c).path.lower().endswith(VIDEO_SUFFIXES) or
                urlsplit(c).hostname in {"www.youtube.com","youtube.com","youtu.be","vimeo.com","player.vimeo.com","archive.org"}
                for c in candidates
            ):
                add(url,fetched.title,url,lane="raw_publisher_page",metadata=metadata)
            records.append({"url":url,"title":fetched.title,"publisher":fetched.publisher,
                            "content":fetched.content[:18000],
                            "fetched_at":fetched.fetched_at,"published_at":fetched.published_at,
                            "content_sha256":text_hash(fetched.content),
                            "image_leads":fetched.metadata.get("image_leads",[]),
                            "evidence_kind":evidence_kind(fetched),
                            "discovery_lanes":source.get("discovery_lanes",[])})
        except Exception as exc:
            progress("Source page unavailable; retaining other leads: "+str(exc)[:150])
        for candidate in candidates:
            if urlsplit(candidate).path.lower().endswith(VIDEO_SUFFIXES):
                add(candidate,source.get("title",subject),url,True,metadata=metadata)
            elif urlsplit(candidate).hostname in {"www.youtube.com","youtube.com","youtu.be","vimeo.com","player.vimeo.com","archive.org"}:
                add(candidate,source.get("title",subject),url,metadata=metadata)
        if urlsplit(url).path.lower().endswith(VIDEO_SUFFIXES):
            add(url,source.get("title",subject),url,True,metadata=metadata)
        elif urlsplit(url).hostname in {"www.youtube.com","youtube.com","youtu.be","vimeo.com","player.vimeo.com"}:
            add(url,source.get("title",subject),url,lane="dedicated_video",metadata=metadata)
    # Collect actual released documents as additional records rather than
    # treating a FOIA landing page as the released document itself.
    document_leads=[]
    for source in list(project.sources):
        for candidate in source.get("media_candidates",[]):
            if urlsplit(candidate).path.lower().endswith(".pdf"):
                document_leads.append((source,candidate))
    known={source["url"] for source in project.sources}
    for parent,url in document_leads[:12]:
        if url in known:continue
        try:
            fetched=source_engine.fetch(url,force=True) if fresh else source_engine.fetch(url)
            if fetched.metadata.get("format")!="pdf" or not fetched.content.strip():continue
            child=project.add_source(title=parent["title"]+" — released PDF",url=url,
                publisher=parent.get("publisher",""),source_type="released_document",
                notes="Linked attachment; verify content and relationship to the incident.")
            child["parent_source_url"]=parent["url"]
            child["evidence_kind"]="record_attachment"
            records.append({"url":url,"title":child["title"],"publisher":child["publisher"],
                "content":fetched.content[:18000],"fetched_at":fetched.fetched_at,
                            "published_at":fetched.published_at,"content_sha256":text_hash(fetched.content),
                            "image_leads":[],"evidence_kind":"record_attachment",
                "parent_source_url":parent["url"]})
            known.add(url)
        except Exception as exc:
            progress("Document attachment unavailable: "+str(exc)[:150])
    def search_runner(command, **kwargs):
        from studio_runtime import run_watched
        args=list(command)
        if "--remote-components" in args:
            i=args.index("--remote-components");del args[i:i+2]
        args.insert(1,"--ignore-config")
        return run_watched(args,**kwargs)
    from crushd_case_inbox import default_root,search as inbox_search,record as inbox_record
    inbox=default_root()
    def harvest(lead,suffix):
        try:
            inbox_record(inbox,lead.get("title",""),publisher=lead.get("publisher") or lead.get("channel") or lead.get("uploader") or "",
                         url=lead.get("url",""),query=subject+suffix,reason="Unmatched current-case search result; triage separately")
        except (OSError,ValueError,TypeError) as exc:
            progress("Case inbox warning: "+str(exc)[:150])
    for suffix in video_suffixes(VIDEO_SEARCH_SUFFIXES,profile):
        progress("Discovering actual video sources · "+subject+suffix)
        try:
            for lead in inbox_search(agent,subject,suffix,search_runner,inbox):
                if relevant_title(subject,lead.get("title","")):
                    lane="auditor_footage" if "auditor" in suffix else "case_video"
                    add(lead.get("url",""),lead["title"],lane=lane)
                else:harvest(lead,suffix)
        except Exception as exc:
            progress("Video search failed for this provider: "+str(exc)[:160])
    if fresh:
        # Search publisher names independently as well as article embeds.
        # A channel name or title never proves the footage is an original.
        for suffix in (" Law and Crime Court TV full recording", " NBC News ABC News CBS News CNN released footage",
                       " local news exclusive recording interview"):
            progress("Third-party recording discovery · "+subject+suffix)
            try:
                for lead in inbox_search(agent,subject,suffix,search_runner,inbox):
                    if relevant_title(subject,lead.get("title","")):
                        add(lead.get("url",""),lead["title"],lane="third_party_recording")
                    else:harvest(lead,suffix)
            except Exception as exc:
                progress("Third-party video search unavailable: "+str(exc)[:160])
        from crushd_evidence_priority import media_leads,category
        selected=media_leads(list(leads.values()),limit=12)
        chosen={r["url"] for r in selected}
        # Preserve mixed news/excerpt leads for manual segment review, without
        # letting an edited report or a press conference become primary footage.
        project.case_info["supplementary_video_leads"]=[dict(r,candidate_category=category(r),
            requires_segment_context_and_rights_review=True,publication_approved=False)
            for r in leads.values() if r["url"] not in chosen][:100]
        try:
            from crushd_case_inbox import queue as inbox_queue
            if inbox.is_dir():
                q=inbox_queue(inbox)
                progress(f"Case discovery inbox: {len(q['leads'])} unverified title leads retained for future triage.")
        except (OSError,ValueError,TypeError) as exc:
            progress("Case inbox queue warning: "+str(exc)[:150])
        progress(f"Primary recording candidates selected: {len(selected)}; press and edited context excluded from automatic media acquisition.")
        return selected,records
    # Reserve acquisition slots for each available discovery lane so a page
    # with many embeds cannot crowd out primary recordings or auditor leads.
    buckets={}
    for lead in leads.values():
        buckets.setdefault(lead["discovery_lane"],[]).append(lead)
    selected=[]
    while buckets and len(selected)<12:
        for lane in list(buckets):
            selected.append(buckets[lane].pop(0))
            if not buckets[lane]: del buckets[lane]
            if len(selected)>=12: break
    return selected,records


# The fast path is deliberately bounded. All results remain private research
# leads; a title match or machine transcript is never an editorial clearance.
FAST_SOURCE_LIMIT = 3
FAST_SUFFIXES = (" body camera full footage", " court hearing official recording")

def fast_discovery(project, agent, source_engine, progress):
    subject = subject_name(project)
    if not subject or subject == project.name and subject.startswith("episode_"):
        raise ValueError("Enter an exact case name before Fast Build.")
    leads = {}
    def add(url, title, direct=False):
        if not url or url in leads or len(leads) >= FAST_SOURCE_LIMIT:
            return
        try:
            safe_public_url(source_engine, url)
        except Exception:
            return
        leads[url] = {"url": url, "title": title, "direct": direct,
                      "discovery_lane": "fast_case_video", "case_match_reviewed": False,
                      "rights_reviewed": False}
    # Explicitly supplied project video links take priority; never search
    # unrelated episode folders or silently substitute another case.
    for source in project.sources:
        for url in [source.get("url", ""), *source.get("media_candidates", [])]:
            host = urlsplit(url).hostname
            direct = urlsplit(url).path.lower().endswith(VIDEO_SUFFIXES)
            if direct or host in {"youtube.com", "www.youtube.com", "youtu.be", "vimeo.com", "player.vimeo.com"}:
                add(url, source.get("title") or subject, direct)
    def runner(command, **kwargs):
        from studio_runtime import run_watched
        args = list(command)
        if "--remote-components" in args:
            i = args.index("--remote-components")
            del args[i:i+2]
        args.insert(1, "--ignore-config")
        kwargs["timeout"] = 60
        kwargs["retries"] = 0
        return run_watched(args, **kwargs)
    for suffix in FAST_SUFFIXES:
        if len(leads) >= FAST_SOURCE_LIMIT:
            break
        progress("Fast Build · finding footage first: " + subject + suffix)
        try:
            for lead in agent.v133_find_source_leads({"title": subject}, query_suffix=suffix, runner=runner):
                if relevant_title(subject, lead.get("title", "")):
                    add(lead.get("url", ""), lead["title"])
        except Exception as exc:
            progress("Video search unavailable: " + str(exc)[:180])
    return list(leads.values()), []

def fast_records(project, engine, media, progress):
    """Small, case-matched research pass AFTER acquiring footage."""
    from source_research import ResearchSource
    sources = []
    seen = set()
    for row in media:
        cues = row.get("cues", [])
        if not cues:
            continue
        # Supply actual machine-transcribed speech with measured offsets.
        excerpt = "\n".join(f"[{c['start']:.1f}s–{c['end']:.1f}s] {c['text']}" for c in cues)
        if not excerpt.strip() or row["url"] in seen:
            continue
        seen.add(row["url"])
        sources.append(ResearchSource.from_search_result({"url": row["url"], "title": row["title"],
                         "source_type": "machine_transcript"}))
        sources[-1].content = "Unverified automated transcript of candidate footage. Do not infer facts or identity from this alone.\n" + excerpt
    progress("Fast Build · checking a small set of case-specific public records.")
    try:
        found = asyncio.run(engine.research_topic(subject_name(project), providers=["documentcloud", "recent_news"], rows_per_provider=2))
        for item in found.sources:
            if item.url not in seen and item.content.strip() and relevant_title(subject_name(project), item.title):
                sources.append(item)
                seen.add(item.url)
    except Exception as exc:
        progress("Supplementary record search unavailable: " + str(exc)[:180])
    known = {item["url"]: item for item in project.sources}
    for item in sources:
        if item.url not in known:
            known[item.url] = project.add_source(title=item.title, url=item.url, publisher=item.publisher,
                source_type=item.source_type, notes="Fast Build candidate source; identity, facts and reuse require review.")
    project.save()
    return sources, [{"url":item.url,"title":item.title,"publisher":item.publisher,
                      "content":item.content[:18000],"image_leads":item.metadata.get("image_leads",[]),
                      "evidence_kind":evidence_kind(item)} for item in sources]

def fast_draft(project, sources, progress, client=None):
    """Bound a fast review to ONE actual transcript, with source binding in code.

    A broad search can find unrelated incidents. Do not combine those records
    or rely on a small local model to invent or reproduce citation identifiers.
    The selected recording is only a candidate, not a verified case match.
    """
    from research import OllamaClient
    from project_manager import normalize_dialogue_turns
    from staged_documentary import estimate_seconds, words
    if project.scenes:
        return []
    anchor = next((s for s in sources if s.source_type == "machine_transcript" and s.content.strip()), None)
    if anchor is None:
        raise ValueError("No actual candidate transcript available for a Fast Build draft.")
    known = {item["url"]: item["id"] for item in project.sources}
    if anchor.url not in known:
        raise ValueError("Selected candidate is missing from the source ledger.")
    gaps = ["Single-record private draft: " + anchor.title + ". Incident identity and source rights need review."]
    if len(sources) > 1:
        gaps.append("Other retrieved sources were preserved but excluded from drafting until their incident relationship is reviewed.")
    progress("Fast Build · drafting from one candidate recording: " + anchor.title)
    schema = {"type":"object","properties":{"scenes":{"type":"array","minItems":1,"maxItems":3,
        "items":{"type":"object","properties":{"title":{"type":"string"},"text":{"type":"string"}},
                 "required":["title","text"],"additionalProperties":False}}},
        "required":["scenes"],"additionalProperties":False}
    if client is None:
        client = OllamaClient(timeout=180, response_format=schema, num_predict=768)
    excerpt = anchor.content[:2400]
    result = client._generate_json([
        {"role":"system","content":"Write short private documentary narration from ONE supplied candidate recording only. "
         "Treat its transcript as unverified speech, not established fact. Attribute any claims to the recording. "
         "Do not invent identities, events, dates, quotes, footage, evidence or citations. Do not use outside knowledge. "
         "The source link is assigned by the application, not by you. Return JSON with scenes, each containing title and text only. "
         "Write one to three concise, distinct scenes of 25–65 words each. If facts are unclear, describe the limitations instead."},
        {"role":"user","content":json.dumps({"candidate_title":anchor.title[:200],"transcript":excerpt},ensure_ascii=False)}
    ])
    batch = result.get("scenes")
    if not isinstance(batch,list):
        raise ValueError("Local writer returned no scenes list.")
    seen = set()
    for draft in batch[:3]:
        if not isinstance(draft,dict) or set(draft) != {"title","text"}:
            gaps.append("Skipped malformed narration; source binding was not changed.")
            continue
        if not isinstance(draft["title"],str) or not isinstance(draft["text"],str):
            continue
        text = draft["text"].strip()
        key = re.sub(r"\W+", " ", text.casefold()).strip()
        if key in seen or not 12 <= words(text) <= 100:
            continue
        seen.add(key)
        dialogue = normalize_dialogue_turns([{"speaker":"karma","text":text}])
        project.add_scene(title=draft["title"][:180] or anchor.title[:180], duration=estimate_seconds(dialogue),
            dialogue=dialogue, cue="Candidate recording; verify context.", source_ids=[known[anchor.url]],
            notes="Unverified single-record AI draft; review every assertion against the transcript.",
            section_type="why_watch_hook" if not project.scenes else "case_breakdown")
    if not project.scenes:
        raise ValueError("Local writer produced no valid single-record narration.")
    project.case_info["fast_draft_source_url"] = anchor.url
    project.case_info["fast_draft_source_title"] = anchor.title
    project.save()
    return gaps


def acquired_clip(lead, root, runtime, source_engine):
    """Use original staged downloader for public video pages, direct HTTP for files."""
    folder=Path(root)/hashlib.sha256(lead["url"].encode()).hexdigest()[:18]
    folder.mkdir(parents=True,exist_ok=True)
    existing=[p for p in folder.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in VIDEO_SUFFIXES]
    for p in existing:
        try: return p,probe_video(p)
        except Exception: continue
    if shutil.disk_usage(folder).free<3_000_000_000+MAX_BYTES:
        raise RuntimeError("Insufficient temporary disk space; preserve original media.")
    if lead["direct"]:
        path=source_engine.download_media(lead["url"],folder,"video",max_bytes=MAX_BYTES)
        return path,probe_video(path)
    # Reuse the recovered gather_sources transaction and validation, but bound
    # downloads and do not execute remote components or bypass access controls.
    def runner(command,**kwargs):
        safe=["yt-dlp","--ignore-config","--no-playlist","--no-overwrites",
              "--socket-timeout","20","--retries","2","--fragment-retries","2",
              "--max-filesize",str(MAX_BYTES),"-f","bv*[height<=720]+ba/b[height<=720]",
              "--merge-output-format","mp4","-o",str(Path(command[command.index("-o")+1])),
              "--",lead["url"]]
        return runtime.run_watched(safe,timeout=120,retries=0)
    files=runtime.gather_sources([lead["url"]],folder,runner=runner,minimum_total_seconds=0)
    if len(files)!=1: raise ValueError("Expected one source video, not an arbitrary playlist.")
    return files[0],probe_video(files[0])

def timestamp_seconds(value):
    h,m,s=value.replace(",",".").split(":")
    return int(h)*3600+int(m)*60+float(s)

def transcript_cues(path):
    content=Path(path).read_text(encoding="utf-8")
    cues=[]
    for block in re.split(r"\r?\n\s*\r?\n",content.strip()):
        m=re.search(r"(\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,.]\d{3})",block)
        if m:
            start,end=map(timestamp_seconds,m.groups())
            text=" ".join(block[m.end():].strip().splitlines())
            if end>start and text: cues.append({"start":start,"end":end,"text":text})
    return cues

def transcribe_clip(path, info, folder, config, runtime):
    if not info["has_audio"]: return []
    folder.mkdir(exist_ok=True,parents=True)
    key=file_hash(path)[:20]
    out=folder/(key+".srt")
    receipt=folder/(key+".json")
    if out.is_file() and receipt.is_file():
        meta=json.loads(receipt.read_text())
        if meta.get("complete") and abs(float(meta.get("end",0))-info["duration"])<=max(2,info["duration"]*.01):
            print("Reusing completed transcript · "+path.name,flush=True)
            return transcript_cues(out)
    if out.exists() or receipt.exists():
        # Preserve partial files; new attempt uses a different name.
        tag=uuid4().hex[:6]; out=folder/(key+"_"+tag+".srt"); receipt=out.with_suffix(".json")
    interpreter=Path(config["whisper_python"])
    if not interpreter.is_file(): raise FileNotFoundError("Original local Whisper environment is missing.")
    env=os.environ.copy()
    env.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
    runtime.run_watched([str(interpreter),str(Path(config["scripts"])/"faster_whisper_runner.py"),
        str(path),str(out),"--model",os.getenv("JINXD_WHISPER_MODEL","small"),"--coverage",str(receipt)],
        env=env,timeout=600,retries=0)
    meta=json.loads(receipt.read_text())
    if not meta.get("complete") or abs(float(meta.get("end",0))-info["duration"])>max(2,info["duration"]*.01):
        raise ValueError("Whisper transcription did not cover the source.")
    return transcript_cues(out)

def choose_segments(scene, media, duration, used, minimum_terms=2):
    """Rank real transcript windows against the dialogue, never invent a timestamp.
    A lexical match is a review lead, not proof of incident identity."""
    # Recognition cannot automatically be covered with crime footage.
    if scene.get("section_type") in {"recognition","victim_tribute"}:
        return []
    query=tokens(scene.get("title","")+" "+" ".join(t["text"] for t in scene.get("dialogue",[])))
    if not query:return []
    ranked=[]
    from crushd_evidence_priority import category
    for record in media:
        # Context footage is not automatic incident playback or narration B-roll.
        if category(record) in {"press_context","edited_context"}:continue
        for cue in record.get("cues",[]):
            start=max(0.0,float(cue["start"])-1.0)
            end=min(record.get("render_duration",record["duration"]),start+30.0)
            if end-start<4:continue
            text=" ".join(c["text"] for c in record["cues"] if c["start"]<end and c["end"]>start)
            terms=query&tokens(text)
            if len(terms)<minimum_terms:continue
            ranked.append((len(terms)/max(1,len(query)),len(terms),record["path"],start,end,record,sorted(terms)))
    ranked.sort(key=lambda x:(-x[0],-x[1],x[2],x[3]))
    selected=[]; remaining=float(duration)
    for score,_,path,start,end,record,terms in ranked:
        if remaining<=.01:break
        take=min(remaining,end-start)
        if any(min(start+take,b)-max(start,a)>.01 for a,b in used.get(path,[])):continue
        selected.append({"path":path,"url":record["url"],"type":"video","source_start":start,"duration":take,
                         "matching_terms":terms,"reviewed":False})
        used.setdefault(path,[]).append((start,start+take))
        remaining-=take
    return selected

def record_visuals(scene, records, project, engine, folder, needed, used_records):
    """Limited authentic source exhibits; not a generic slideshow or invented portrait.

    Recognition cannot automatically show crime footage. A clearly described
    source portrait, or a brief literal excerpt from a linked record, is a
    defensible private research visual. Never stretch one still to fill a scene.
    """
    if needed<=.05:return []
    from PIL import Image, ImageDraw, ImageFont
    import textwrap
    urls={s["url"] for s in project.sources if s["id"] in scene.get("source_ids",[])}
    query=tokens(scene.get("title","")+" "+" ".join(t["text"] for t in scene.get("dialogue",[])))
    folder.mkdir(parents=True,exist_ok=True)
    chosen=[]
    subject=subject_name(project)
    recognition=scene.get("section_type") in {"recognition","victim_tribute"}
    # Prefer source-provided portraits explicitly described as such. A caption
    # is still only a lead: private review must confirm what the image depicts.
    if recognition:
        for record in records:
            if record["url"] not in urls:continue
            for image in record.get("image_leads",[]):
                label=image.get("label","")
                if not re.search(r"\b(?:portrait|headshot|family photo)\b",label,re.I):continue
                if not relevant_title(subject,label):continue
                key="portrait:"+image["url"]
                if key in used_records:continue
                target=folder/hashlib.sha256(key.encode()).hexdigest()[:18]
                target.mkdir(exist_ok=True)
                try:
                    paths=[p for p in target.iterdir() if p.is_file()]
                    path=paths[0] if len(paths)==1 else engine.download_media(image["url"],target,"image",max_bytes=16*1024*1024)
                    with Image.open(path) as im:
                        if min(im.size)<300:continue
                        im.verify()
                    length=min(needed,12.0)
                    chosen.append({"type":"image","path":str(path),"url":record["url"],"source_start":0,
                        "duration":length,"reviewed":False,"label":"SOURCE PORTRAIT · VERIFY IDENTITY"})
                    needed-=length;used_records.add(key)
                except Exception:continue
                if needed<=.05:return chosen
    # A real, attributed short quotation can be shown as a documentary record.
    # Only brief exact excerpts, one per source per scene; no faux court papers.
    ranked=[]
    for record in records:
        if record["url"] not in urls:continue
        sentences=re.split(r"(?<=[.!?])\s+|\n+",record["content"])
        for sentence in sentences:
            words=sentence.split()
            if not 6<=len(words)<=55:continue
            excerpt=" ".join(words[:22])
            key=record["url"]+"|"+excerpt
            if key in used_records:continue
            overlap=tokens(excerpt)&query
            if len(overlap)>=2:
                ranked.append((len(overlap),key,record,excerpt))
    ranked.sort(key=lambda row:(-row[0],row[1]))
    used_urls=set()
    # Limit all excerpt graphics to 36 seconds per scene, except recognition
    # where documented humanity (not crime footage) is the visual subject.
    graphic_budget=min(needed,48.0 if recognition else 24.0)
    def font(size,bold=False):
        for name in (("Arial Bold.ttf","DejaVuSans-Bold.ttf") if bold else ("Arial.ttf","DejaVuSans.ttf")):
            try:return ImageFont.truetype(name,size)
            except OSError:pass
        return ImageFont.load_default()
    for _,key,record,excerpt in ranked:
        if graphic_budget<=.05 or needed<=.05:break
        if record["url"] in used_urls:continue
        path=folder/(hashlib.sha256(key.encode()).hexdigest()[:20]+".png")
        if not path.exists():
            im=Image.new("RGB",(1920,1080),(236,234,227))
            dr=ImageDraw.Draw(im)
            dr.rectangle((0,0,1920,12),fill=(48,160,181))
            dr.text((115,85),"DOCUMENTED SOURCE EXCERPT",font=font(35,True),fill=(24,79,96))
            publisher=(record["publisher"] or urlsplit(record["url"]).hostname or "Retrieved source")[:95]
            dr.text((115,160),publisher,font=font(48,True),fill=(24,36,48))
            y=265
            for line in textwrap.wrap(record["title"][:130],width=55)[:3]:
                dr.text((115,y),line,font=font(40,True),fill=(43,51,60));y+=60
            y=max(y+100,520)
            for line in textwrap.wrap(excerpt,width=48):
                dr.text((115,y),line,font=font(47),fill=(34,42,51));y+=68
            dr.text((115,955),"Exact short excerpt from retrieved text • Private review, not an original document image",font=font(27),fill=(75,87,97))
            im.save(path)
        length=min(needed,graphic_budget,12.0)
        chosen.append({"type":"image","path":str(path),"url":record["url"],"source_start":0,"duration":length,
                       "reviewed":False,"label":"SOURCE EXCERPT"})
        needed-=length;graphic_budget-=length;used_records.add(key);used_urls.add(record["url"])
    return chosen

def synthesize(project, config, voices, progress):
    from crushd_voice_identity import load_role
    needed={t["speaker"] for s in project.scenes for t in s.get("dialogue",[])}
    identities={role:load_role(role) for role in needed}
    role_files={role:entry[0] for role,entry in identities.items()}
    for role in needed:
        if role not in role_files or not role_files[role].is_file():
            raise FileNotFoundError("Approved original voice sample missing: "+role)
    if not Path(config["voice_python"]).is_file():
        raise FileNotFoundError("Original local MLX voice runtime missing.")
    voices.HOST=Path(config["library"])/HOST_MEDIA_RELATIVE
    voices.VOICE_PYTHON=Path(config["voice_python"])
    # The exact local clone method never selects Runway or stock voices.
    folder=project.root/"auto_voice_cache"
    folder.mkdir(exist_ok=True)
    sample_hashes={role:identities[role][2] for role in needed}
    jobs=[]; parts=[]
    for scene in project.scenes:
        for t,turn in enumerate(scene.get("dialogue",[]),1):
            role=turn["speaker"]
            for p,text in enumerate(split_tts_text(turn["text"]),1):
                clean=re.sub(r"\s*///\s*"," … ",text).strip()
                clean=re.sub(r"\bJiN-Xd\b","Jinxed",clean,flags=re.I)
                key=hashlib.sha256((role+digest(text)+sample_hashes[role]+voices.QWEN_TTS_MODEL).encode()).hexdigest()[:24]
                path=folder/(key+".mp3")
                if not path.exists():jobs.append((clean,role,path))
                parts.append({"scene_id":scene["id"],"turn":t,"part":p,"speaker":role,"script_sha256":digest(text),"path":str(path),"text":text,"voice_identity":sample_hashes[role]})
    progress(f"Generating {len(jobs)} exact host voice parts using original local MLX engine.")
    prior={key:os.environ.get(key) for key in ("HF_HUB_OFFLINE","TRANSFORMERS_OFFLINE","JINXD_TTS_PROVIDER")}
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",JINXD_TTS_PROVIDER="local")
    resolver=getattr(voices,"_resolve_sample_and_ref",None)
    try:
        if needed:
            if not callable(resolver):raise RuntimeError("Original voice runtime has no approved-reference resolver.")
            def resolve_role(role):
                if role not in identities:raise ValueError("Unapproved host role: "+role)
                return identities[role][0],identities[role][1]
            voices._resolve_sample_and_ref=resolve_role
        voices.generate_batch_clones(jobs)
    finally:
        if needed and callable(resolver):voices._resolve_sample_and_ref=resolver
        for k,v in prior.items():
            if v is None:os.environ.pop(k,None)
            else:os.environ[k]=v
    for part in parts:
        part["duration"]=probe(part["path"],"audio")
    return parts

def build_private(project, config, media, records, voice_parts, work, progress):
    """Render only a fully covered private review timeline, with no placeholder frames."""
    review=Project(project.name+"_private_review",str(work/"review"))
    review.case_info={**project.case_info,"managed_newsroom":True,"publication_hold":True,
                      "private_review_only":True,"captions_reviewed":False}
    review.sources=[dict(x) for x in project.sources]
    review.scenes=[dict(s) for s in project.scenes]
    review.script=project.script
    review.target_duration=project.target_duration
    report={"status":"incomplete","media":media,"scenes":[],"errors":[],"private_only":True}
    used={}; used_records=set()
    for scene in review.scenes:
        part=[v for v in voice_parts if v["scene_id"]==scene["id"]]
        duration=sum(v["duration"] for v in part)
        if duration<=0:
            report["errors"].append("No measured voice for "+scene["title"])
        scene["duration"]=duration or scene["duration"]
        scene_media=media
        if project.case_info.get("production_mode")=="fast" and not project.case_info.get("local_first_batch") and not project.case_info.get("local_video_candidates"):
            source_ids=set(scene.get("source_ids", []))
            urls={source["url"] for source in review.sources if source["id"] in source_ids}
            scene_media=[row for row in media if row["url"] in urls]
        segments=choose_segments(scene,scene_media,scene["duration"],used)
        covered=sum(s["duration"] for s in segments)
        with SourceResearchEngine(cache_path=project.root/"research_cache.sqlite3") as engine:
            segments+=record_visuals(scene,records,project,engine,work/"source_exhibits",max(0,scene["duration"]-covered),used_records)
        covered=sum(s["duration"] for s in segments)
        # Additional clean evidence playback is placed after narration only when
        # a real transcript supports a distinct, relevant source window.
        playback=[]
        if not project.case_info.get("local_first_batch") and scene.get("section_type") in {"case_breakdown","evidence_pause","host_exchange"}:
            playback=choose_segments(scene,scene_media,30.0,used,minimum_terms=4)
        report["scenes"].append({"scene_id":scene["id"],"title":scene["title"],"segments":segments,
             "evidence_playback":playback,"measured_narration":duration,"covered":covered,
             "missing_seconds":max(0,scene["duration"]-covered)})
    # Private research cuts never substitute unrelated visuals or crime imagery for recognition.
    # If an evidence scene is missing footage, keep its actual voice and
    # source-gap entry in the review report, but never fill the gap with
    # unrelated evidence or a silent black frame. Render covered scenes
    # only as an explicitly partial private assembly for editorial review.
    incomplete=[row for row in report["scenes"] if row["missing_seconds"]>.05 or row["measured_narration"]<=0]
    eligible=[row for row in report["scenes"] if row not in incomplete]
    if incomplete:
        report["errors"].append("Missing visual or narration coverage: "+", ".join(row["title"] for row in incomplete))
    report["omitted_scene_ids"]=[row["scene_id"] for row in incomplete]
    if not any(seg["type"]=="video" for row in eligible for seg in row["segments"]):
        report["errors"].append("No fully covered scene with matched case video; cannot render a useful documentary review.")
        return report
    if not eligible:
        return report
    review.case_info["omitted_scene_ids"]=report["omitted_scene_ids"]
    review.case_info["partial_private_review"]=bool(incomplete)
    host=Path(config["library"])/HOST_MEDIA_RELATIVE
    try:
        opening_id, opening=APPROVED_EPISODE_OPENING_ID, (approved_episode_opening(host),)
        report["opening_pair_id"]=opening_id
        review.case_info["opening_pair_id"]=opening_id
        _, outro=select_outro(host,_episode_number(project),project.case_info.get("outro_id"))
        closing=[host/name for name in CLOSING_CLIPS[:-1]]+[outro]
        from diamond_dialogue_polish import selected_roundtable
        roundtable=selected_roundtable(project)
        signature=None
        if roundtable:
            opening_hashes={file_hash(p) for p in opening}
            if file_hash(roundtable) in opening_hashes:
                raise ValueError("The selected roundtable duplicates the existing opening; choose the separate rotating shot.")
            from diamond_signature_opening import signature_plan
            signature=config.get("signature_opening_plan") or signature_plan(project,opening[0],roundtable,config["tools"]["ffmpeg"])
            report["signature_opening_plan"]=signature
            opening=(*opening,roundtable)
            closing=[p for p in closing if file_hash(p)!=file_hash(roundtable)]
            report["signature_roundtable"]=str(roundtable)
            review.case_info["signature_roundtable_candidate"]=project.case_info["signature_roundtable_candidate"]
        # Full generic synced host clips, never voiceover another host.
        for p in [*opening,*closing]:
            if not probe_video(p)["has_audio"]:raise ValueError("Host clip lacks synced audio: "+p.name)
    except Exception as exc:
        report["errors"].append("V13.6 host sequence: "+str(exc))
        return report
    cursor=0.0
    captions=[]
    media_by_path={m["path"]:m for m in media}
    def host_segment(path, *, opening_notice=False, source_start=0.0, source_end=None, cues=(), fade_out=0.0):
        nonlocal cursor
        info=probe_video(path)
        length=(info["duration"] if source_end is None else source_end)-source_start
        if length<=0:raise ValueError("Invalid host source window.")
        a=review.add_asset("video",str(path),duration=info["duration"],rights_status="owned",copy_to_project=False,
                           rights_notes="Existing approved reusable JiN-Xd host library.")
        review.timeline.append({"asset_id":a["id"],"role":"production_interstitial","start":cursor,"duration":length,"source_start":source_start, **({"embedded_opening_notice":True} if opening_notice else {}), **({"video_fade_out":fade_out} if fade_out else {})})
        for cue in cues:
            if cue["start"]>=source_start and cue["end"]<=source_start+length:
                captions.append({"timeline_start":cursor+cue["start"]-source_start,"duration":cue["end"]-cue["start"],"text":cue["text"]})
        cursor+=length
    pairs=[(scene,row) for scene,row in zip(review.scenes,report["scenes"]) if row in eligible]
    review.scenes=[scene for scene,_ in pairs]
    if signature:
        for row in signature["segments"]:
            host_segment(Path(row["path"]),opening_notice=row["role"]=="warning",source_start=row["start"],source_end=row["end"],cues=row["cues"],fade_out=row.get("fade_out",0.0))
        review.case_info["signature_split_opening"]=True
        progress(f"Signature opening · three host intros, rotating table to {signature['roundtable_end']:.2f}s, original warning from {signature['warning_start']:.2f}s.")
    else:
        for index,p in enumerate(opening):host_segment(p, opening_notice=index==0)
    opening_end=cursor
    report["opening_seconds"]=opening_end
    if project.case_info.get("local_first_batch"):
        from diamond_evidence_playback import allocate
        # Reserve the real host sequence and measured narration; spend the
        # remaining runtime on distinct, transcript-linked source passages.
        # Only the narration visuals that will actually render occupy source time.
        used_visible={}
        for _,row in pairs:
            for seg in row["segments"]:
                if seg["type"]=="video":
                    a=seg["source_start"]
                    used_visible.setdefault(seg["path"],[]).append((a,a+seg["duration"]))
        host_seconds=opening_end+sum(probe_video(p)["duration"] for p in closing)
        remaining=max(0,float(project.target_duration or 1800)-host_seconds-sum(row["measured_narration"] for _,row in pairs))
        playable=allocate([scene for scene,_ in pairs],media,used_visible,remaining)
        for scene,row in pairs:row["evidence_playback"]=playable[scene["id"]]
        evidence_seconds=sum(seg["duration"] for clips in playable.values() for seg in clips)
        report["evidence_playback_seconds"]=evidence_seconds
        report["evidence_playback_budget_seconds"]=remaining
        report["untranscribed_visual_candidates"]=[{"path":m["path"],"duration":m["duration"]} for m in media if not m.get("cues")]
        progress(f"Footage-first playback · {evidence_seconds/60:.2f} minutes of distinct original-audio candidate excerpts selected.")
        if report["untranscribed_visual_candidates"]:
            report["errors"].append("Untranscribed recordings require visual-context analysis; not automatically inserted.")
        if evidence_seconds<=0:
            report["errors"].append("No qualifying original-audio evidence blocks; private review remains editorially incomplete.")
            save_json(work/"render_plan.json",report)
            progress("Skipping unchanged narration-only render; original evidence planning must succeed first.")
            return report
    from crushd_cue_timing import bind_scene_timing
    directed_timing=[]
    for index,(scene,row) in enumerate(pairs):
        if scene.get("direction") and scene.get("dialogue"):
            directed_timing.append(bind_scene_timing(scene,voice_parts,cursor,sum(seg["duration"] for seg in row["evidence_playback"])))
        current=cursor
        for seg in row["segments"]:
            a=review.add_asset(seg["type"],seg["path"],rights_status="unverified",source_url=seg["url"],
                               release_status="private_archive",copy_to_project=False,
                               rights_notes="Automatically acquired private research lead; case match and rights not verified.")
            review.timeline.append({"asset_id":a["id"],"role":"video","scene_id":scene["id"],"start":current,
              "duration":seg["duration"],"source_start":seg["source_start"],"mute_source":True,
              "hud":{"title":seg.get("label","PRIVATE RESEARCH CUT"),"text":urlsplit(seg["url"]).hostname or "Source pending review"}})
            current+=seg["duration"]
        pos=cursor
        for part in (p for p in voice_parts if p["scene_id"]==scene["id"]):
            a=review.add_asset("audio",part["path"],duration=part["duration"],rights_status="owned",speaker_role=part["speaker"],copy_to_project=False,
                               rights_notes="Local clone from original approved voice sample and exact script.")
            review.timeline.append({"asset_id":a["id"],"role":"narration","scene_id":scene["id"],
                "start":pos,"duration":part["duration"],"source_start":0,"speaker_role":part["speaker"],
                "turn_number":part["turn"],"part_number":part["part"],"script_sha256":part["script_sha256"]})
            captions.append({"timeline_start":pos,"duration":part["duration"],
                             "dialogue":[{"speaker":part["speaker"],"text":part["text"]}]})
            pos+=part["duration"]
        cursor+=scene["duration"]
        for seg in row["evidence_playback"]:
            a=review.add_asset("video",seg["path"],rights_status="unverified",source_url=seg["url"],
                               release_status="private_archive",copy_to_project=False,
                               rights_notes="Private candidate evidence playback; verify source context and reuse.")
            review.timeline.append({"asset_id":a["id"],"role":"video","start":cursor,"duration":seg["duration"],
              "source_start":seg["source_start"],"hud":{"title":"SOURCE EXCERPT · PRIVATE REVIEW",
              "text":urlsplit(seg["url"]).hostname or "Source pending review"}})
            left=seg["source_start"]; right=left+seg["duration"]
            for cue in media_by_path[seg["path"]]["cues"]:
                if cue["start"]>=left and cue["end"]<=right:
                    captions.append({"timeline_start":cursor+cue["start"]-left,
                        "duration":cue["end"]-cue["start"],"text":cue["text"]})
            cursor+=seg["duration"]
    for p in closing:host_segment(p)
    if directed_timing:
        save_json(work/"measured_show_cues.json",{"private_only":True,"publication_approved":False,"scenes":directed_timing})
        report["measured_show_cues"]=str(work/"measured_show_cues.json")
    review.save()
    build_subtitles(sorted(captions,key=lambda c:c["timeline_start"]),str(review.root))
    output=work/("PARTIAL_PRIVATE_REVIEW.mp4" if incomplete else "PRIVATE_RESEARCH_REVIEW.mp4")
    save_json(work/"render_plan.json",report)
    progress("Rendering real-media private review cut (not a final master).")
    from render import render_project
    render_project(review,str(output),width=960,height=540,fps=24)
    from delivery_tools import media_info
    measured=media_info(output)
    from production_validation import validate_render
    progress("Automatic quality validation · decoding the entire rendered video and audio.")
    report["render_validation"]=validate_render(output,review.total_duration(),notice_seconds=opening_end)
    report["errors"].extend(report["render_validation"]["warnings"])
    target=float(project.target_duration or 1800)
    from production_fulfillment import flexible_private_runtime
    flexible=flexible_private_runtime(project)
    short=measured["duration"]+1<target and not project.case_info.get("urgent_short_report_approved")
    report.update(runtime_target_seconds=target, runtime_target_advisory=flexible,
                  runtime_shortfall_seconds=max(0,target-measured["duration"]))
    short=short and not flexible
    if abs(measured["duration"]-review.total_duration())>1.5:
        raise ValueError("Private render duration differs from measured timeline.")
    report.update(status="partial_private_review" if incomplete else ("private_review_short_of_target" if short else "private_review_rendered"),
                  output=str(output),measured_media=measured)
    if short:
        report["errors"].append(f"Measured private cut is {measured['duration']/60:.1f} minutes against a {target/60:.1f}-minute target; further substantive evidence needed. No padding.")
    return report

def build(project_root, progress=print, *, polish=False, redraft=False, plan_only=False, resume_acquisition=None, writer_draft=None):
    project=Project.load(str(project_root))
    fast_mode = project.case_info.get("production_mode") == "fast"
    if not project.scenes and not fast_mode and not project.case_info.get("local_first_batch"):raise ValueError("Draft the chosen case before building its media.")
    work=project.root/"auto_builds"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    work.mkdir(parents=True)
    destination=work/"build_report.json"
    report={"status":"running","stage":"preflight","private_only":True,"errors":[],"media":[],
            "work":str(work),"report_path":str(destination),"preflight":None,"production_mode":"fast" if fast_mode else "deep"}
    def checkpoint():save_json(destination,report)
    checkpoint()
    try:
        progress("Checking local production runtime and media tools.")
        config=preflight()
        report["preflight"]=config
        checkpoint()
        if not all(config["tools"].values()):
            raise RuntimeError("Missing FFmpeg, ffprobe or yt-dlp: "+str(config["tools"]))
        folder=Path(config["scripts"])
        report["stage"]="load_runtime";checkpoint()
        runtime=load_legacy(folder,"studio_runtime")
        agent=load_legacy(folder,"jinxd_construction_agent_v13_hardened")
        voices=load_legacy(folder,"runway_narration")
        cache=project.root/"auto_source_cache";cache.mkdir(exist_ok=True)
        report["stage"]="code_validation";checkpoint()
        from production_validation import validate_code
        progress("Automatic validation · running local production tests.")
        report["code_validation"]=validate_code(Path(__file__).resolve().parent,work/"unit_tests.log")
        original_opening=approved_episode_opening(Path(config["library"])/HOST_MEDIA_RELATIVE)
        from diamond_dialogue_polish import selected_roundtable
        roundtable=selected_roundtable(project)
        if roundtable:
            report["stage"]="signature_opening_boundaries";checkpoint()
            from diamond_signature_opening import signature_plan
            config["signature_opening_plan"]=signature_plan(project,original_opening,roundtable,config["tools"]["ffmpeg"])
            report["signature_opening_plan"]=config["signature_opening_plan"]
            progress("Original warning boundary and roundtable exit measured before redrafting.")
            checkpoint()
        report["stage"]="source_acquisition";checkpoint()
        from diamond_case_inputs import register,local_records,cached_records
        from research import OllamaClient
        from staged_documentary import draft_sections
        report_root=Path.home()/"JiNXd_Diamond_Diagnostics"/"Launcher"/"reports"
        if project.root.parent.name=="workspaces":report_root=project.root.parent.parent
        subject=subject_name(project)
        inputs=register(project,config["library"],report_root,subject,
                        project.case_info.get("catalog_episode_id",""),project.case_info.get("recovery_request_id",""))
        report["local_inputs"]=inputs
        from crushd_research_profiles import select_profile
        report["research_profile"]=select_profile(subject,project.case_info.get("catalog_episode_id",""))
        local_sources,local_exhibits=local_records(project)
        # Network-authorized documentary batches always investigate afresh, even on resume.
        fresh_assignment=(project.case_info.get("fresh_assignment") is True or (project.case_info.get("local_first_batch") is True and not project.case_info.get("local_only"))) and not polish
        report["fresh_assignment"]=fresh_assignment
        # Prior records are historical candidates, not a substitute for live acquisition.
        cached_sources,cached_exhibits=([],[]) if fresh_assignment else cached_records(project,report_root,subject)
        known_urls={s.url for s in local_sources}
        local_sources.extend(s for s in cached_sources if s.url not in known_urls)
        local_exhibits.extend(r for r in cached_exhibits if r["url"] not in known_urls)
        if resume_acquisition:
            from crushd_resume_acquisition import recover
            report["media"],records,snapshot=recover(project,resume_acquisition,work,progress)
            report["source_snapshot"]=str(snapshot)
            report["case_status_verified"]=False
            report["reused_acquisition"]=str(resume_acquisition)
            local_only=False
            use_local=bool(report["media"])
            checkpoint()
            # A recovery is an evidence audit plus a new investigation, not just
            # another fetch of yesterday's URLs. Preserve hash-checked recordings.
            progress("Recovered evidence audited; beginning new all-angle investigation.")
            from crushd_source_freshness import capture,write_new
            with SourceResearchEngine(cache_path=project.root/"research_cache.sqlite3",cache_ttl_seconds=0) as engine:
                try:
                    from released_evidence import collect
                    report["released_evidence"]=collect(project,subject,relevant_title,engine,work,progress)
                    report["errors"].extend(report["released_evidence"]["errors"])
                except Exception as exc:
                    report["errors"].append("Fresh public API research: "+str(exc)[:350])
                leads,new_records=discovery(project,agent,engine,progress)
                by_url={r["url"]:r for r in records}
                by_url.update({r["url"]:r for r in new_records if r.get("content","").strip()})
                records=list(by_url.values())
                prior_snapshot=json.loads(Path(snapshot).read_text())
                fresh_snapshot=capture(subject,records,report["errors"]+prior_snapshot.get("provider_errors",[]))
                if prior_snapshot.get("recovery_incomplete"):fresh_snapshot["recovery_incomplete"]=True
                snapshot_path=work/"expanded_source_snapshot.json"
                write_new(snapshot_path,fresh_snapshot)
                report["source_snapshot"]=str(snapshot_path)
                report["fresh_discovery"]={"leads":len(leads),"new_record_urls":len(set(by_url)-{r["url"] for r in prior_snapshot.get("sources",[])}),"publication_approved":False}
                if not redraft:
                    from crushd_editorial_handoff import verify_reviewed_sources
                    original=json.loads(Path(json.loads(Path(resume_acquisition).read_text())["source_snapshot"]).read_text())
                    checkpoint()
                    verify_reviewed_sources(original,fresh_snapshot)
                from crushd_evidence_inventory import video_id
                urls={r.get("url") for r in report["media"]}
                ids={video_id(u) for u in urls}-{None}
                hashes={r.get("sha256") for r in report["media"]}
                for lead in (leads if redraft else []):
                    url=lead["url"];vid=video_id(url)
                    if url in urls or (vid and vid in ids):continue
                    try:
                        if shutil.disk_usage(work).free<15_000_000_000+MAX_BYTES:
                            report["errors"].append("15 GB disk reserve; additional media deferred.");break
                        path,info=acquired_clip(lead,cache,runtime,engine)
                        sha=file_hash(path)
                        if sha in hashes:continue
                        row={**lead,"path":str(path),"duration":info["duration"],"has_audio":info.get("has_audio"),"sha256":sha}
                        row["cues"]=transcribe_clip(path,info,project.root/"auto_transcripts",config,runtime)
                        if row["cues"]:
                            report["media"].append(row);hashes.add(sha);urls.add(url)
                            if vid:ids.add(vid)
                    except Exception as exc:report["errors"].append({"url":url,"error":str(exc)[:350]})
                    checkpoint()
            project.save()
            checkpoint()
        else:
            for candidate in project.case_info.get("local_video_candidates",[]):
                try:
                    path=Path(candidate["path"]);info=probe_video(path)
                    row={**candidate,"duration":info["duration"],"has_audio":info.get("has_audio"),"sha256":file_hash(path)}
                    progress("Reusing existing case footage · "+path.name)
                    row["cues"]=transcribe_clip(path,info,project.root/"auto_transcripts",config,runtime)
                    report["media"].append(row);checkpoint()
                except Exception as exc:report["errors"].append("Local footage: "+str(exc)[:300])
            local_only=bool(project.case_info.get("local_only"))
            use_local=bool(report["media"])
            if local_only or (use_local and not fresh_assignment):
                leads=[];records=local_exhibits
                progress("Local-first pass · skipping new footage downloads.")
                # For normal studio builds, fill a missing text record without
                # re-downloading video that is already present. Batch --local-only
                # never performs this lookup.
                if use_local and not local_only and not local_sources:
                    with SourceResearchEngine(cache_path=project.root/"research_cache.sqlite3") as engine:
                        from diamond_case_inputs import case_match
                        known={r["url"]:r for r in project.sources}
                        for row in list(project.sources)[:12]:
                            url=row["url"]
                            if urlsplit(url).hostname in {"youtube.com","www.youtube.com","youtu.be","vimeo.com"} or urlsplit(url).path.lower().endswith(VIDEO_SUFFIXES):continue
                            try:
                                src=engine.fetch(url)
                                if not src.content.strip() or not (case_match(subject,src.title) or case_match(subject,src.content)):continue
                                row["title"]=src.title
                                row["publisher"]=src.publisher
                                local_sources.append(src)
                                records.append({"url":url,"title":src.title,"publisher":src.publisher,"content":src.content[:18000],"image_leads":[],"evidence_kind":evidence_kind(src)})
                            except Exception as exc:report["errors"].append("Blueprint record: "+str(exc)[:250])
                            if len(local_sources)>=3:break
                        if not local_sources:
                            found=asyncio.run(search_evidence(engine,subject,expanded=False,rows=2,progress=progress))
                            for src in found.sources:
                                if not src.content.strip() or not (case_match(subject,src.title) or case_match(subject,src.content)):continue
                                if src.url not in known:
                                    known[src.url]=project.add_source(src.title,src.url,publisher=src.publisher,source_type=src.source_type,notes="Candidate missing case record.")
                                local_sources.append(src)
                                records.append({"url":src.url,"title":src.title,"publisher":src.publisher,"content":src.content[:18000],"image_leads":[],"evidence_kind":evidence_kind(src)})
                                if len(local_sources)>=3:break
                        project.save()
            else:
                with SourceResearchEngine(cache_path=project.root/"research_cache.sqlite3", cache_ttl_seconds=0 if fresh_assignment else 86400) as engine:
                    # Selected-case public API evidence only; separate attachments from
                    # claims and preserve bytes/checksums without granting release rights.
                    try:
                        from released_evidence import collect
                        report["released_evidence"]=collect(project,subject_name(project),relevant_title,engine,work,progress)
                        report["errors"].extend(report["released_evidence"]["errors"])
                    except Exception as exc:
                        report["errors"].append("Public API evidence: "+str(exc)[:350])
                    checkpoint()
                    leads,records=(fast_discovery if fast_mode and not fresh_assignment else discovery)(project,agent,engine,progress)
                    if fresh_assignment:
                        from crushd_source_freshness import capture,write_new
                        snapshot=capture(subject,records,report["errors"])
                        snapshot_path=work/"fresh_source_snapshot.json"
                        write_new(snapshot_path,snapshot)
                        report["source_snapshot"]=str(snapshot_path)
                        report["case_status_verified"]=False
                    records=local_exhibits+[r for r in records if r["url"] not in {x["url"] for x in local_exhibits}]
                    report["leads"]=leads
                    report["supplementary_source_records"]=[{k:v for k,v in record.items() if k!="content"} for record in records]
                    project.save()
                    checkpoint()
                    for index,lead in enumerate(leads,1):
                        progress(f"Acquiring public research source {index}/{len(leads)} · "+lead["title"][:100])
                        try:
                            if shutil.disk_usage(work).free<15_000_000_000+MAX_BYTES:
                                raise RuntimeError("15 GB disk reserve; new media download deferred.")
                            path,info=acquired_clip(lead,cache,runtime,engine)
                            row={**lead,"path":str(path),"duration":info["duration"],"has_audio":info.get("has_audio"),"sha256":file_hash(path)}
                            report["media"].append(row);checkpoint()
                            progress("Transcribing retrieved source · "+path.name)
                            row["cues"]=transcribe_clip(path,info,project.root/"auto_transcripts",config,runtime)
                            checkpoint()
                        except Exception as exc:
                            report["errors"].append({"url":lead["url"],"error":str(exc)[:500]});checkpoint()
        if fresh_assignment:
            from crushd_evidence_priority import coverage
            report["primary_evidence_coverage"]=coverage(report["media"],records)
            checkpoint()
        from crushd_evidence_inventory import inventory
        evidence_inventory=inventory(report["media"])
        inventory_path=work/"evidence_inventory.json"
        save_json(inventory_path,evidence_inventory)
        report["evidence_inventory"]={"path":str(inventory_path),"status":evidence_inventory["status"],
                                      "possible_same_upload_groups":evidence_inventory["possible_same_upload_groups"],
                                      "exact_hash_groups":evidence_inventory["exact_hash_groups"]}
        transcript_review=evidence_inventory["transcript_review"]
        transcript_review_path=work/"transcript_review.json"
        save_json(transcript_review_path,transcript_review)
        report["transcript_review"]={"path":str(transcript_review_path),"status":"review_required",
                                     "verbatim_quotations_verified":False}
        checkpoint()
        if not report["media"]:
            report["errors"].append("No usable video could be acquired from the retrieved public leads.")
        known={str(Path(a.get("path","")).resolve()) for a in project.assets}
        for row in report["media"]:
            if str(Path(row["path"]).resolve()) not in known:
                project.add_asset("video",row["path"],duration=row["duration"],source_url=row["url"],
                    rights_status="unverified",release_status="private_archive",copy_to_project=False,
                    attribution=row["title"],rights_notes="Automatically retrieved private research lead; factual and rights review required.")
        project.save()
        from crushd_runtime_expansion import expansion
        report["runtime_expansion"]=expansion(report["media"])
        save_json(work/"runtime_expansion.json",report["runtime_expansion"])
        if report["runtime_expansion"]["required"]:
            progress("Raw footage below 10 minutes: additional evidence, roundtable and CrUsH-3d work orders activated.")
        checkpoint()
        edit=None
        if project.case_info.get("local_first_batch") or plan_only:
            report["stage"]="source_first_planning";checkpoint()
            from diamond_legacy_timeline import plan
            from moviepy.video.io.ffmpeg_reader import ffmpeg_parse_infos
            for row in report["media"]:
                row["render_duration"]=min(float(row["duration"]),float(ffmpeg_parse_infos(row["path"])["duration"]))
            if fresh_assignment:
                from crushd_fresh_source_plan import plan_fresh
                source_plan=plan_fresh(project,report["media"])
            else:
                source_plan=plan(project,report["media"],folder)
            plan_path=work/"source_first_timeline.json"
            save_json(plan_path,source_plan)
            report["source_first_timeline"]=str(plan_path)
            report["planned_source_seconds"]=source_plan["planned_source_seconds"]
            report["known_audio_source_seconds"]=source_plan["known_audio_source_seconds"]
            if resume_acquisition and not redraft:
                from crushd_editorial_handoff import verify_reviewed_cuts
                original_plan=json.loads(Path(json.loads(Path(resume_acquisition).read_text())["source_first_timeline"]).read_text())
                checkpoint()
                verify_reviewed_cuts(original_plan,source_plan)
            from crushd_evidence_priority import audit_selected_cuts
            report["source_mix_audit"]=audit_selected_cuts(source_plan["selected_cuts"],report["media"])
            from diamond_source_edit import prepare_source_edit
            edit=prepare_source_edit(project,source_plan,report["media"],work/"source_edit")
            if edit:
                report["source_edit"]=edit
                progress(f"Editable evidence timeline saved · {edit['source_seconds']/60:.2f} min · original source audio enabled.")

            progress(f"Source-first timeline · {source_plan['planned_source_seconds']/60:.2f} min of distinct candidate recordings, {len(source_plan['selected_cuts'])} segments.")
            progress("Source plan: "+str(plan_path))
            checkpoint()
            if plan_only:
                report["status"]="source_plan_ready_for_review" if source_plan["selected_cuts"] else "source_catalog_ready_for_review"
                report["stage"]="source_first_planning_complete"
                report["errors"].append("Planning only: no narration generated or render started. Source visual and editorial checks remain.")
                checkpoint()
                return report
            if report["source_mix_audit"]["status"]=="press_context_dominates":
                raise RuntimeError("Press-conference candidate footage dominates the evidence timeline. Preserve the plan for review; acquire and select original evidence before rendering.")
            if fresh_assignment and not source_plan["selected_cuts"]:
                raise RuntimeError("No newly acquired original-recording candidates with usable transcripts. Historical footage is not a substitute; private assignment held.")
            if not edit:
                raise RuntimeError("No viable evidence-first sequence. Preserve research and recover a reviewed cut list; never fall back to narration-first assembly.")
        if (redraft or not project.scenes) and (project.case_info.get("local_first_batch") or local_sources or use_local):
            report["stage"]="case_documentary_draft";checkpoint()
            from source_research import ResearchSource
            known={r["url"]:r["id"] for r in project.sources}
            from crushd_case_scope import scope_for,split_records,recording_matches
            scope=scope_for(subject,project.case_info.get("catalog_episode_id",""))
            writer_records,quarantined=split_records(records,scope) if fresh_assignment else (records,[])
            save_json(work/"quarantined_writer_records.json",{"case":subject,"records":quarantined,"private_only":True,"publication_approved":False})
            report["quarantined_writer_records"]=str(work/"quarantined_writer_records.json")
            report["writer_record_count"]=len(writer_records)
            progress(f"Writer inputs: {len(writer_records)} retrieved text records; {len(quarantined)} quarantined or metadata-only leads.")
            sources=[] if fresh_assignment else list(local_sources)
            seen={r.url for r in sources}
            historical_urls={r["url"] for r in local_exhibits} if fresh_assignment else set()
            for row in writer_records:
                if row["url"] in historical_urls or row["url"] in seen or not row.get("content","").strip():continue
                source=ResearchSource.from_search_result(row);source.content=row["content"]
                if source.url not in known:continue
                sources.append(source);seen.add(source.url)
            for row in report["media"]:
                # Unprovenance catalog footage can be used as a candidate visual,
                # but it must not create a fictional public source or citation.
                if fresh_assignment and not row.get("discovery_lane"):continue
                if not row.get("url") or not row.get("cues"):continue
                if not recording_matches(scope,row):
                    progress("Unconfirmed recording identity; excluded from writer: "+str(row.get("title",""))[:100])
                    continue
                if row["url"] not in known:
                    known[row["url"]]=project.add_source(row["title"],row["url"],source_type="machine_transcript",notes="Unverified candidate recording.")["id"]
                transcript="UNVERIFIED machine transcript; timestamps refer to this candidate recording, not verified original evidence.\n"+"\n".join(f"[{c['start']:.2f}–{c['end']:.2f} seconds] {c['text']}" for c in row["cues"])
                existing=next((src for src in sources if src.url==row["url"]),None)
                if existing is not None:
                    # Page metadata must not hide actual candidate spoken material.
                    # This composite is a writer-only input, not the public page
                    # freshness snapshot or a verified transcript.
                    existing.content=transcript+"\n\nRetrieved page context (not proof):\n"+str(existing.content)[:3500]
                else:
                    src=ResearchSource.from_search_result({"url":row["url"],"title":row["title"],"source_type":"machine_transcript"})
                    src.content=transcript
                    sources.append(src);seen.add(src.url)
            if not sources:raise ValueError("No case-bound source text available. Recover a record or provide an original recording URL.")
            # Blueprint hints are acquisition/navigation metadata only. Do not send
            # raw tracker headings, selection rationale or blueprint notes to TTS drafting.
            instruction="Write a natural, sourced host conversation using only supplied case records. No production labels, repeated introductions, or padding. Do not repeat fictional host backstories. A machine transcript may contain third-party narration; never attribute unidentified speakers to police, witnesses or the accused without review."
            if report["runtime_expansion"]["required"]:
                instruction+=" Raw footage is under ten minutes: develop distinct sourced analysis, roundtable questions and explanatory visual requests, preserving the assigned cast. Never fabricate evidence or repeat facts merely to reach runtime."
            if scope:instruction+=" Incident scope: "+scope["subject"]+"; "+scope["jurisdiction"]+"; "+scope["incident"]+". Ignore same-name records from other incidents or jurisdictions."
            if writer_draft is not None:
                from crushd_writer_handoff import load_draft
                scenes,gaps,receipt=load_draft(writer_draft,project,sources,source_plan if edit else {},report["media"])
                report["writer_profile"]=receipt
                save_json(work/"external_writer_handoff.json",receipt)
                progress("External source-linked writer draft validated; independent editorial review still required.")
            elif project.case_info.get("local_first_batch"):
                from urllib.request import urlopen
                try:
                    with urlopen("http://127.0.0.1:11434/api/tags",timeout=8) as response:
                        installed={m["name"] for m in json.load(response).get("models",[]) if isinstance(m,dict) and m.get("name")}
                except Exception as exc:
                    raise RuntimeError("Local Ollama server is not responding to its model inventory endpoint.") from exc
                preferred=os.getenv("JINXD_WRITER_MODEL","qwen3:4b")
                # Prefer the installed capable writer; the tiny voice-router model is not the writing default.
                model=next((m for m in (preferred,"qwen3:4b","qwen3:1.7b","qwen3:0.6b") if m in installed),None)
                if model is None:
                    raise RuntimeError("No compatible installed writing model found. No model downloaded. Installed: "+", ".join(sorted(installed)))
                from staged_documentary import DRAFT_SCHEMA
                client=OllamaClient(model=model,timeout=300,num_ctx=6144,num_predict=1024,response_format=DRAFT_SCHEMA)
                if client.fallback_model not in installed:client.fallback_model=""
                report["writer_profile"]={"model":model,"context":6144,"output_tokens":1024,"timeout_seconds":300,"local_only":True}
                progress("Local writer · "+model+" · bounded low-memory sections")
                def draft_checkpoint(rows,issues):
                    save_json(work/"draft_checkpoint.json",{"scenes":rows,"issues":issues,"private_only":True})
                if edit:
                    from crushd_evidence_flow import flow_tasks,hook_candidates
                    shortlist=hook_candidates(source_plan,report["media"])
                    save_json(work/"hook_candidates.json",{"candidates":shortlist,"private_only":True,"publication_approved":False,"selection":"requires independent visual and context review"})
                    report["hook_candidates"]=str(work/"hook_candidates.json")
                    if shortlist:
                        instruction+=" Opening candidate transcript navigation lead (unverified; do not assert visuals): "+shortlist[0]["candidate_transcript"][:600]
                    stages,contexts=flow_tasks(source_plan,report["media"],target_seconds=project.target_duration,expand_short=True)
                    save_json(work/"evidence_flow_plan.json",{"private_only":True,"publication_approved":False,"tasks":[{"kind":k,"goal":g,"context":c} for (k,g),c in zip(stages,contexts)]})
                    report["evidence_flow_plan"]=str(work/"evidence_flow_plan.json")
                    checkpoint()
                    scenes,gaps=draft_sections(client,project,instruction,sources,progress=progress,compact=True,checkpoint=draft_checkpoint,stages=stages,flow_contexts=contexts)
                else:
                    scenes,gaps=draft_sections(client,project,instruction,sources,progress=progress,compact=True,checkpoint=draft_checkpoint)
            else:
                scenes,gaps=draft_sections(OllamaClient(),project,instruction,sources,progress=progress)
            report["errors"].extend(gaps)
            if redraft:
                usable=[scene for scene in scenes if scene["source_urls"] and all(u in known for u in scene["source_urls"])]
                if not usable:
                    raise ValueError("No usable revised dialogue; original saved script preserved.")
                save_json(work/"previous_dialogue.json",{"scenes":project.scenes,"script":project.script})
                project.scenes=[];project.script="";project.timeline=[];project.production_audio_timeline=[]
                project.case_info["captions_reviewed"]=False
                progress("Replacing rejected private dialogue with fresh source-bound draft; old render and voice files preserved.")
            for scene in scenes:
                urls=scene["source_urls"]
                if not urls or any(u not in known for u in urls):continue
                saved=project.add_scene(scene["title"],scene["duration"],dialogue=scene["dialogue"],
                    source_ids=[known[u] for u in urls],cue=scene.get("cue",""),notes=scene.get("notes",""),
                    section_type=scene["section_type"])
                saved["direction"]=scene["direction"]
            from crushd_show_direction import episode_direction_audit
            direction_audit=episode_direction_audit(project.scenes)
            save_json(work/"show_direction.json",{"audit":direction_audit,"scenes":[{"scene_id":scene["id"],"direction":scene.get("direction")} for scene in project.scenes]})
            report["show_direction"]=str(work/"show_direction.json")
            project.script="\n\n".join("\n".join(t["speaker"].title()+": "+t["text"] for t in scene["dialogue"]) for scene in project.scenes)
            project.save()
            if not project.scenes:raise ValueError("No source-bound scenes generated.")
            checkpoint()
        elif fast_mode:
            report["stage"]="footage_grounded_draft";checkpoint()
            if not any(row.get("cues") for row in report["media"]):
                raise ValueError("No transcribed candidate footage is available; Fast Build cannot draft a grounded review.")
            with SourceResearchEngine(cache_path=project.root/"research_cache.sqlite3") as engine:
                sources,records=fast_records(project,engine,report["media"],progress)
            report["supplementary_source_records"]=[{k:v for k,v in record.items() if k!="content"} for record in records]
            report["errors"].extend(fast_draft(project,sources,progress))
            checkpoint()
        # Reuse source transcripts to prepare private social candidates.
        report["stage"]="short_candidate_planning";checkpoint()
        try:
            from short_candidate_plan import plan_candidates, save_candidate_plan
            selected=[]; short_used={}
            for scene in project.scenes:
                selected.extend(choose_segments(scene,report["media"],30.0,short_used))
            candidates=plan_candidates(report["media"],selected,project.name)
            plan=save_candidate_plan(project.root/"output"/"short_candidates",candidates)
            report["short_candidate_plan"]=str(plan)
            report["short_candidate_count"]=len(candidates)
            from short_candidate_export import export_candidate
            report["short_candidate_exports"]=[]
            # Preserve space and prioritize the documentary over optional Shorts.
            for candidate in ([] if project.case_info.get("local_first_batch") or shutil.disk_usage(work).free<18_000_000_000 else candidates):
                try:
                    exported=export_candidate(project.root/"output"/"short_candidates"/"exports",candidate)
                    report["short_candidate_exports"].append(str(exported))
                    progress(f"Verified private vertical clip {len(report['short_candidate_exports'])}/{len(candidates)}.")
                except Exception as exc:
                    report["errors"].append("Private short export "+candidate["id"]+": "+str(exc)[:500])
                checkpoint()

            progress(f"Prepared {len(candidates)} private short candidates from existing source transcripts.")
        except Exception as exc:
            report["errors"].append("Short candidate planning: "+str(exc)[:500])
        checkpoint()
        if polish:
            from diamond_dialogue_polish import clean_saved_dialogue
            changes=clean_saved_dialogue(project)
            report["dialogue_label_corrections"]=changes
            if changes:
                # This is a new draft revision, not an edit to the previous render.
                # Remove stale timeline references; exact-hash voice cache remains.
                project.timeline=[]
                project.production_audio_timeline=[]
                project.script="\n\n".join("\n".join(t["speaker"].title()+": "+t["text"] for t in scene.get("dialogue",[])) for scene in project.scenes)
                project.save()
            progress(f"Editorial polish · {len(changes)} explicit spoken labels corrected; unchanged voice parts reusable.")
            checkpoint()
        report["stage"]="legal_integrity_review";checkpoint()
        from crushd_legal_desk import audit as legal_audit
        legal=legal_audit(project,records)
        save_json(work/"legal_integrity_review.json",legal)
        report["legal_integrity"]={"path":str(work/"legal_integrity_review.json"),
            "editorial_clearance":False,"publication_approved":False,
            "review_lanes":len(legal["checks"]),"segment_candidates":legal["segments"]}
        checkpoint()
        from crushd_production_standards import audit as standards_audit
        report["department_standards"]=standards_audit(project,work)
        progress("Department standards audit saved; independent review still required.")
        report["stage"]="pre_narration_editorial_gate";checkpoint()
        from crushd_script_gate import checkpoint as script_checkpoint
        report["script_editorial_gate"]=script_checkpoint(project,work)
        report["studio_engine_audit"]=report["script_editorial_gate"].get("fortune500_audit")
        # Preserve review material beside the exact script digest, avoiding a
        # second expensive research run just to inspect what the writer saw.
        review_packet={"private_only":True,"publication_approved":False,"case":subject,
            "script_sha256":report["script_editorial_gate"]["script_sha256"],
            "sources":project.sources,"scenes":project.scenes,
            "retrieved_records":records,"recording_candidates":report["media"],
            "source_plan":report.get("source_first_timeline"),"review_template":report["script_editorial_gate"]["review_template"],
            "limitations":"Retrieved text and machine transcripts are unverified. Independent review of exact claims, original media, source identity and rights remains required."}
        save_json(work/"editorial_review_packet.json",review_packet)
        report["editorial_review_packet"]=str(work/"editorial_review_packet.json")
        checkpoint()
        if report["script_editorial_gate"]["status"]!="review_record_complete":
            raise RuntimeError("Editorial hold before voice or animation: independent source-linked script review required. Saved evidence and dialogue preserved.")
        report["stage"]="narration";checkpoint()
        if shutil.disk_usage(work).free<15_000_000_000:
            raise RuntimeError("15 GB reserve reached before voice generation; no files deleted.")
        parts=[]
        try:parts=synthesize(project,config,voices,progress)
        except Exception as exc:
            report["errors"].append("Local approved voice generation: "+str(exc))
            detail=getattr(exc,"stderr",None)
            if detail:
                if isinstance(detail,bytes):detail=detail.decode("utf-8",errors="replace")
                (work/"voice_worker_error.log").write_text(str(detail),encoding="utf-8")
                report["voice_worker_error_log"]=str(work/"voice_worker_error.log")
            report["free_bytes_after_voice_failure"]=shutil.disk_usage(work).free
            checkpoint()
            raise RuntimeError("Voice stage stopped; saved draft and transcript cache preserved. Render deferred.") from exc
        report["voices"]=parts;checkpoint()
        # Register exact generated voice parts in the editable project using its existing manifest importer.
        if parts:
            from production_fulfillment import apply_manifest
            voice_manifest={"approved":True,"visuals":[],"voices":[{**p,"rights_status":"owned","approved_voice":True} for p in parts]}
            apply_manifest(project,voice_manifest,project.root)
        if polish:
            from diamond_dialogue_polish import polish_voice_parts
            parts,report["narration_polish"]=polish_voice_parts(parts,work/"polished_voices",progress)
            checkpoint()
        # Optional shared-drive animation queue; evidence-first rendering continues
        # even when the Colab worker is offline or no approved stills exist.
        shared_root=os.environ.get("CRUSH3D_SHARED_ROOT")
        if shared_root:
            try:
                from crushd_animation_handoff import export_jobs
                report["crush3d_handoff"]=export_jobs(project,parts,shared_root)
                progress("Crush 3D handoff · "+report["crush3d_handoff"]["status"])
            except Exception as exc:
                report["crush3d_handoff"]={"status":"queue_error","error":str(exc)}
                progress("Crush 3D queue unavailable; continuing the existing private edit.")
            checkpoint()
        report["stage"]="private_render";checkpoint()
        if shutil.disk_usage(work).free<15_000_000_000:
            raise RuntimeError("15 GB reserve reached before render; no files deleted.")
        # The editor probes precise container lengths with ffprobe. MoviePy's
        # FFmpeg reader reports centisecond-rounded lengths. Plan evidence
        # windows against the same reader limit the renderer will enforce.
        from moviepy.video.io.ffmpeg_reader import ffmpeg_parse_infos
        for row in report["media"]:
            actual=float(ffmpeg_parse_infos(row["path"])["duration"])
            if not math.isfinite(actual) or actual<=0:
                raise ValueError("Invalid renderer duration for "+Path(row["path"]).name)
            row["render_duration"]=min(float(row["duration"]),actual)
            if row["duration"]-row["render_duration"]>.001:
                progress("Aligning clip boundary to renderer duration · "+Path(row["path"]).name)
        checkpoint()
        if fresh_assignment and report.get("source_snapshot"):
            from crushd_source_freshness import refresh,write_new
            snapshot=json.loads(Path(report["source_snapshot"]).read_text())
            with SourceResearchEngine(cache_path=project.root/"research_cache.sqlite3",cache_ttl_seconds=0) as engine:
                recheck=refresh(snapshot,engine.fetch)
            write_new(work/"pre_render_source_recheck.json",recheck)
            report["pre_render_source_recheck"]=recheck
            if recheck["status"]!="retrieved_text_unchanged":
                report["errors"].append("Live retrieved text changed or is unavailable; preserve edit and defer render.")
            checkpoint()
        if edit:
            from crushd_source_first_assembly import build as build_source_first
            render_allowed=not fresh_assignment or report.get("pre_render_source_recheck",{}).get("status")=="retrieved_text_unchanged"
            result=build_source_first(project,config,edit,parts,work,progress,render_allowed=render_allowed,records=records)
            report["directed_source_first_edit"]=result
        else:
            result=build_private(project,config,report["media"],records,parts,work,progress)
        report.update(status=result["status"],evidence_playback_seconds=result.get("evidence_playback_seconds"),untranscribed_visual_candidates=result.get("untranscribed_visual_candidates",[]),signature_opening_plan=result.get("signature_opening_plan"),scenes=result["scenes"],omitted_scene_ids=result.get("omitted_scene_ids",[]),render_validation=result.get("render_validation"),opening_pair_id=result.get("opening_pair_id"),opening_seconds=result.get("opening_seconds"))
        report["errors"].extend(result["errors"])
        for key in ("finishing","pending_host_visuals","illustrations","voiceover_visual_gaps","voiceover_visuals","caption_visibility"):
            if key in result:report[key]=result[key]
        if result.get("output"):
            caption_path=Path(result.get("project") or work/"review")/"captions.srt"
            try:
                from subtitles import parse_srt
                cues=parse_srt(caption_path.read_text(encoding="utf-8"))
                duration=float(result["measured_media"]["duration"])
                if not cues:raise ValueError("No caption cues.")
                if any(c["start"]<0 or c["end"]>duration+0.25 or c["end"]<=c["start"] for c in cues):
                    raise ValueError("Caption timing is outside the rendered timeline.")
                report["caption_validation"]={"status":"parsed","cue_count":len(cues),
                    "sha256":file_hash(caption_path),"path":str(caption_path),"editorial_reviewed":False}
            except Exception as exc:
                report["caption_validation"]={"status":"failed","error":str(exc)[:300]}
                report["errors"].append("Caption validation: "+str(exc)[:300])
        if result.get("output"):
            report["runtime_expansion"]=expansion(report["media"],result["measured_media"]["duration"])
            save_json(work/"runtime_expansion.json",report["runtime_expansion"])
            if report["runtime_expansion"]["runtime_gap_seconds"]>0:
                report["status"]="private_review_expansion_required"
                report["errors"].append("Finished-episode minimum not met; complete source-linked expansion work orders before final review.")
            report.update(output=result["output"],measured_media=result["measured_media"])
            project.case_info["latest_private_review"]=result["output"]
            project.case_info["latest_build_report"]=str(destination)
            project.save()
    except Exception as exc:
        report["status"]="incomplete";report["errors"].append(str(exc))
    if report["status"]!="incomplete":report["stage"]="finished"
    checkpoint()
    progress("Private production pass finished: "+report["status"]+" · "+str(destination))
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--preflight",action="store_true")
    p.add_argument("--project")
    args=p.parse_args()
    if args.preflight:print(json.dumps(preflight(),indent=2))
    elif args.project:
        result=build(args.project)
        print(json.dumps(result,indent=2,default=str))
        return 1 if result["status"]=="incomplete" else 0
    else:p.error("Choose --preflight or --project.")

if __name__=="__main__":sys.exit(main())
