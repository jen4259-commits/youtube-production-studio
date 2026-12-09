"""Evidence-first discovery for Radar and the selected-case media builder.

Search lanes indicate how a lead was found, not whether it is authentic,
case-matched, licensed or an official record. Keep all retrieved leads private
until the existing review gates are satisfied.
"""
from __future__ import annotations
import re
from urllib.parse import urlsplit
from google_query import SearchQuery

REGISTRIES=("documentcloud","muckrock","internet_archive","archive_media","library_of_congress","wikimedia_commons")
SOURCE_LANES=("public_records","official_release","auditor_footage","news_context")
VIDEO_SEARCH_SUFFIXES=(
    " official police body camera full original release",
    " full dashcam original recording",
    " full booking surveillance CCTV original recording",
    " original bystander witness cell phone video",
    " original 911 call dispatch audio recording",
    " full interrogation recorded interview",
    " full court hearing public record",
    " first amendment auditor original recording public records",
)

def evidence_kind(source):
    url=str(getattr(source,"url","") or "")
    host=(urlsplit(url).hostname or "").lower()
    typ=str(getattr(source,"source_type","") or "").lower()
    if host.endswith((".gov",".mil")) or host in {"gov","mil"}:
        return "government_host"
    for domain in ("documentcloud.org","muckrock.com","archive.org","loc.gov","commons.wikimedia.org","courtlistener.com","govinfo.gov","chicagocopa.org","lapdonline.org"):
        if host==domain or host.endswith("."+domain):
            return "record_repository"
    if "documentcloud" in typ or "muckrock" in typ or "internet archive" in typ:
        return "record_repository"
    if host in {"youtube.com","www.youtube.com","youtu.be","vimeo.com","player.vimeo.com"}:
        return "video_platform"
    return "other"

def evidence_priority(source):
    return {"government_host":3,"record_repository":2,"video_platform":1,"other":0}[evidence_kind(source)]

def lanes_for(query, expanded=True):
    rule=SearchQuery(query)
    registry=rule.registry_text()
    lanes=[]
    if registry:
        from public_collections import optional_provider_status
        status=optional_provider_status()
        enabled=tuple(name for name in ("national_archives","courtlistener") if status[name])
        lanes.append(("public_records",registry,REGISTRIES+enabled))
    if expanded and registry:
        lanes.extend([
            ("official_release",f"({query}) site:gov",("recent_news",)),
            ("dedicated_collections",query,("dedicated_collections",)),
            ("auditor_footage",f'({query}) (bodycam OR "body camera" OR "first amendment audit" OR "public records" OR "dashcam")',("recent_news",)),
        ])
    lanes.append(("news_context",query,("recent_news",)))
    return lanes

async def search_evidence(engine, query, *, expanded=True, rows=3, progress=None, legal=False, profile=None):
    """Run each lane even if another succeeds; use existing no-key providers.

    Explicit user filters are evaluated on every accepted record. Provider
    result limits and inaccessible pages may prevent finding all material.
    """
    from source_research import ResearchReport
    rule=SearchQuery(query)
    report=ResearchReport(query=query)
    by_url={}
    lanes=lanes_for(query,expanded)
    if legal:
        # Fresh documentary assignments use explicit sequential provider phases.
        # Keep the older general discovery path unchanged for other callers.
        from public_collections import optional_provider_status
        status=optional_provider_status()
        registry=rule.registry_text() or query
        lanes=[
            ("muckrock_deep",registry,("muckrock",)),
            ("archive_deep",registry,("internet_archive","archive_media")),
            ("record_repositories",registry,("documentcloud","library_of_congress")+(("national_archives",) if status.get("national_archives") else ())),
        ]
        from crushd_research_profiles import ordered_lanes
        for lane,term in ordered_lanes((
            ("bodycam","body camera bodycam full original release"),
            ("dashcam","dash camera original recording"),
            ("surveillance","CCTV booking surveillance original recording"),
            ("emergency_calls","911 emergency call dispatch audio radio recording"),
            ("witness_recording","bystander witness cell phone original video"),
            ("interview","interrogation recorded interview"),
            ("court_transcript","court transcript docket plea judgment order"),
            ("incident_records","incident report use of force report complaint affidavit"),
        ),profile):
            lanes.append((lane,query+" "+term,("muckrock","documentcloud","historical_news")))
        lanes.append(("official_release",f"({query}) site:gov",("historical_news",)))
        from public_collections import optional_provider_status
        enabled=optional_provider_status()
        legal_providers=("documentcloud","historical_news")+(("courtlistener",) if enabled.get("courtlistener") else ())
        lanes.extend([
            ("defense_records",query+" defense counsel motion brief argument",legal_providers),
            ("prosecution_records",query+" prosecution response court ruling",legal_providers),
            ("legal_status",query+" judgment sentence appeal latest ruling",legal_providers),
            ("police_policy",query+" department policy in effect officer report training procedure",("muckrock","documentcloud","historical_news")),
            ("legal_authority",query+" applicable statute court opinion constitutional due process",legal_providers),
            ("historical_legal_authority",query+" law in effect incident date statute effective date controlling precedent",legal_providers),
            ("current_legal_authority",query+" current law statutory amendments subsequent appellate decisions precedent overruled superseded",legal_providers),
            ("victim_impact",query+" victim impact statement family statement sentencing",legal_providers),
            ("victim_life",query+" family remembrance community memorial obituary victim biography",("historical_news","documentcloud")),
            ("aftermath",query+" family community aftermath public statement impact",("historical_news","documentcloud")),
            ("ripple_effect",query+" public statements community impact family impact institutional response",("historical_news","documentcloud")),
            ("noncourt_status",query+" investigation findings administrative review charging decision disciplinary action",legal_providers),
            ("overlooked_record",query+" exhibits transcripts disputed evidence excluded evidence correction",legal_providers),
            ("independent_review",query+" independent investigation oversight complaint inspector general findings",legal_providers),
            ("changed_status",query+" latest appeal amended judgment remand correction case update",legal_providers),
            ("opposing_accounts",query+" witness testimony conflicting accounts defense response prosecution response",legal_providers),
            ("jurisdiction_records",query+" court decision official judgment case law police oversight",legal_providers),
        ])
        for n,term in enumerate((profile or {}).get("specialized_queries",[]),1):
            lanes.append(("category_"+str(n),query+" "+term,legal_providers))
        # Newsrooms and specialist court publishers can host original exhibits,
        # full hearings, interviews and records; their reporting remains secondary.
        # Explicit publisher lanes avoid letting general RSS ranking hide them.
        for name,domains in (
            ("court_media",("lawandcrime.com","courttv.com")),
            ("national_broadcast",("nbcnews.com","abcnews.go.com","cbsnews.com","cnn.com")),
            ("public_wire",("apnews.com","reuters.com","pbs.org")),
            ("canadian_reporting",("cbc.ca","ctvnews.ca","globalnews.ca")),
        ):
            domain_query=" OR ".join("site:"+domain for domain in domains)
            lanes.append((name,f"({query}) ({domain_query})",("historical_news",)))
        lanes.append(("local_and_regional_reporting",query+" local reporting interview public records",("historical_news",)))
        # Raw publisher recordings need a dedicated search lane rather than
        # competing with generic criminal-case coverage. Historical stories
        # are eligible; labels remain navigation hints, never source clearance.
        lanes.append(("raw_publisher_recordings",f'({query}) ("raw video" OR "raw interview" OR "uncut footage" OR "unedited video")',("historical_news",)))
        lanes.append(("news_context",query,("historical_news",)))
        lanes.append(("fresh_news_update",query,("recent_news",)))
    for lane,term,providers in lanes:
        if progress:progress(f"Searching {lane.replace('_',' ')} · {query}")
        try:
            result=await engine.research_topic(term,providers=list(providers),rows_per_provider=rows)
        except Exception as exc:
            report.provider_errors[lane]=f"{type(exc).__name__}: {exc}"
            continue
        report.provider_errors.update({f"{lane}:{name}":error for name,error in result.provider_errors.items()})
        for source in result.sources:
            if (not source.content.strip() and not source.metadata.get("media_candidates")) or (rule.explicit and not rule.matches(source)):
                continue
            key=source.url
            previous=by_url.get(key)
            if previous:
                previous.metadata["discovery_lanes"]=list(dict.fromkeys(previous.metadata["discovery_lanes"]+[lane]))
                previous.metadata["media_candidates"]=list(dict.fromkeys(previous.metadata.get("media_candidates",[])+source.metadata.get("media_candidates",[])))
                for k,v in source.metadata.items():
                    if k not in previous.metadata:previous.metadata[k]=v
                if not previous.content.strip() and source.content.strip():
                    previous.content=source.content
                continue
            metadata=dict(getattr(source,"metadata",{}) or {})
            metadata["discovery_lanes"]=list(dict.fromkeys(metadata.get("discovery_lanes",[])+[lane]))
            metadata["evidence_kind"]=evidence_kind(source)
            source.metadata=metadata
            by_url[key]=source
    report.sources=sorted(by_url.values(),key=lambda source:-evidence_priority(source))
    return report
