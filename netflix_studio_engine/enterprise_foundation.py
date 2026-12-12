"""Enterprise foundation: local-first capability inventory and fail-closed media proof.
No capability is declared production-ready merely because it is listed.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

# Shared inventory for the master control deck; adapters remain unverified.
DEPARTMENTS = {
    "investigation": ("OSINT", "federal/state docket and case law", "statutes and regulations", "corporate registries", "FOIA drafting and tracking", "timeline and contradiction matrix", "local RAG vault", "entity/evidence map", "3D evidence board", "PDFKit/Vision OCR with page citations", "EXIF/GPS and tampering indicators", "geospatial reconstruction", "witness consistency (not lie detection)", "Internet Archive/Wayback"),
    "press_desk": ("PIO and prosecutor statement parser", "statement/evidence cross-check", "right of reply drafts and tracking", "fair-report attribution review", "on-air statement cards", "corrections monitor"),
    "legal": ("E&O risk review", "defamation/privacy/likeness review", "fair-use four-factor assessment", "rights and chain of title", "legal freshness", "redaction review", "end-credit disclosures", "E&O audit packet and script clearance database", "appearance/location releases and license restrictions", "music cue sheets and digital asset rights ledger", "local release portal and rights expiry alerts", "face/license plate detection tracking and opaque redaction with full-frame coverage verification", "document OCR and irreversible PII redaction including hidden text and metadata checks", "audio identity protection and timestamped profanity bleeping", "logo greeking on derivatives without misleading evidence alteration", "ExifTool/FFmpeg metadata sanitization of publication copies only", "TV Parental Guidelines and MPA descriptor suggestions (not official ratings)", "territory-specific rating metadata and platform suitability review", "local Whisper transcript compliance and profanity scanner", "FTC sponsorship disclosure cues and platform disclosure checklist", "FCC/CVAA applicability review and caption accessibility validation", "fail-closed publication scan with redaction audit and original SHA-256 preservation", "commercial clearance and redaction products as benchmarks only; no paid execution"),
    "writing": ("evidence-grounded research and script agents", "series bible", "episode memory", "beat sheet", "subtext dialogue", "camera blocking metadata", "semantic script and beat parser with source-linked cues", "scene polarity", "dramatic irony", "therefore/but causality", "ticking clock", "want/need conflict", "setup/payoff ledger", "cold open/in medias res", "B-story thematic mirror", "independent script doctor"),
    "performance": ("approved voice casting router", "multi-voice table read", "breath and pacing annotations", "line retakes", "forced alignment", "facial blendshapes and performance capture", "lip sync", "performance and lip-sync orchestrator", "local Ollama semantic planning", "approved Kokoro/Piper voice adapters only", "Rhubarb mouth cue adapter", "multilingual dub and subtitles"),
    "facial_animation": ("canonical approved voice WAV and SHA-256 identity lock before facial processing", "audio-to-face engine routing with zero paid credits and cloud GPU availability preflight", "NVIDIA Audio2Face-3D CUDA/TensorRT cloud candidate with model license review", "NeuroSync facial coefficients candidate with revenue-conditioned license and model access review", "MetaHuman Animator audio-driven performance benchmark and optional licensed adapter", "Rhubarb CLI and offline Blender Vosk extension local baseline", "MuseTalk and LatentSync post-render refinement candidates for synthetic or authorized performance plates only", "Faceit, iClone AccuLips, JALI, SALSA, Meta XR Audio LipSync, UNOMi, Sync and Runway Act-One benchmarks; no automatic paid execution", "engine-neutral timestamped facial curve manifest with audio checksum, fps, rig mapping, model version and provenance", "ARKit-compatible blendshape calibration and missing-channel rejection", "coarticulation, jaw and tongue controls where rig supports them; blink and gaze layering", "shot-specific active speaker isolation and silent character mouth closure", "independent audiovisual sync, identity, temporal flicker, occlusion and expression quality benchmark", "candidate promotion only after measured quality improvement, license and cost checks, hardware test, and rollback rehearsal", "preserve original evidence; no synthetic mouth alteration on evidentiary footage"),
    "cinematography": ("autonomous director of photography and shared shot manifest", "virtual camera composition solver with rule of thirds and eyelines", "180-degree axis and over-the-shoulder coverage with intentional exceptions", "multicamera coverage and shot selection handoff to editorial", "dynamic focal length and depth of field with focus pulling", "procedural handheld and stabilized Steadicam motion", "collision-aware crane dolly and orbit camera paths", "three-point lighting and tracked rim separation", "shot-level light linking and shadow exclusion", "procedural gobos and light cookies", "IES photometric profiles and blackbody Kelvin lighting", "volumetric froxel fog and light shafts where supported", "ACES/OpenColorIO colorscript and LUT management", "physical lens imperfections anamorphic bokeh vignette and halation", "non-destructive OpenUSD shot lighting overrides", "gray and chrome sphere lookdev calibration renders", "previs-to-final camera lens blocking lock and render validation", "iPad manual director controls and camera previews", "local Blender and Three.js adapters; measured hardware and zero-credit preflight"),
    "volumetric_realism": ("volumetric capture and biomechanical realism division within digital human engineering", "Nerfstudio/gsplat Apache-2.0 CUDA cloud candidate for static captured sets; dynamic 4D humans require separately validated models", "Jawset Postshot free plan and GVHMR noncommercial benchmarks only unless separately licensed; no paid execution", "Bolinga and Niantic spatial relighting research candidates pending source and license verification", "NVIDIA ArtisanGS research benchmark for localized Gaussian selection and editing, not a production-ready adapter", "SAM 3D Body and Momentum Human Rig candidates for image-based anatomy and pose recovery; validate topology, animation export and license separately", "MediaPipe pose landmarks and Blender IK local motion baseline with gravity alignment, foot contact, joint limits and retarget validation", "FLUX.2 Klein 4B Apache-2.0 reference image candidate; Qwen-Image variant-specific license and hardware review; restricted weights excluded from commercial execution", "Seedream 4.5 and Luma Ray3 commercial quality benchmarks only", "LivePortrait micro-expression candidate blocked until all dependencies including face-analysis weights are cleared for commercial use", "physical skin microtexture, subsurface scattering, asymmetric details, cloth microfolds and hair flyaways", "non-destructive lens grain, halation, chromatic aberration, calibrated depth of field and lighting wrap on synthetic shots", "separate splat capture and rigged mesh master; no assumption that static splats are riggable or relightable", "cloud GPU preflight, model checksum receipts, no paid fallback and local proxy previews", "independent motion QC for foot sliding, ground contact, joint limits, silhouette and temporal texture consistency", "never treat generated skin, motion or altered frames as original evidence; retain and label derivatives", "benchmark against existing approved character pipeline before promotion; preserve identity and rollback"),
    "digital_humans": ("autonomous character technical director and 3D-first identity-preserving character pipeline", "MPFB2/MakeHuman and Blender Rigify local character creation baseline; verify individual asset licenses", "preserve approved character meshes, face, body proportions, wardrobe and voice identity via versioned asset hashes", "Meta SAM 3D Body reference-image mesh and pose recovery candidate subject to model license, consent and hardware review", "full-body skeletal motion retargeting with foot locking, IK, collision checks and contact-driven Foley", "breathing, weight shifting, gaze, hand and finger articulation and secondary motion", "subsurface skin shading, groom, cloth physics and physically based materials", "MetaHuman ML Deformer, Ten24, Character Creator/SkinGen/AccuPOSE, Autodesk Flow Studio and Human Generator commercial benchmarks or separately authorized no-cost adapters", "MimicMotion and Champ pose-conditioned neural video candidates; inspect dependencies and weight licenses", "Wan 2.2 TI2V-5B standard 24GB GPU candidate; HunyuanVideo 1.5 standard minimum 14GB GPU with offload; cloud hardware preflight required", "ComfyUI controlled neural refinement with pose and reference conditioning; IC-Light and model-specific Flux/Juggernaut/LoRA license checks", "Seedance, Higgsfield SoulCast/Cinema Studio, Veo/Flow, Kling and HeyGen Avatar IV commercial reference benchmarks only", "cloud-first content-addressed model and asset storage; stage weights into ephemeral authorized free GPU runtime only when compute is available", "separate approved reusable rigged character master from disposable generated video derivatives", "independent silhouette, anatomy, identity, temporal stability, foot sliding, occlusion, clothing and lip-sync QC", "never apply synthetic performance or motion reconstruction to original evidentiary media; label dramatized reenactments", "promotion only after measured improvement, compatible commercial-use licensing, zero paid credits and rollback test"),
    "virtual_production": ("previs/techvis/scouting", "OpenUSD scene switcher and asset references", "drag/drop assets", "PBR/MaterialX", "motivated three-point/rim lighting", "cinematography lens and framing engine", "automated staging and blocking solver", "motivated lighting and colorscript controller", "autonomous multicamera editor", "shot-level screen direction and eyeline checks", "Three.js interactive viewport", "headless Blender final render", "optional Godot/Unreal adapters subject to hardware and licensing benchmarks", "virtual cameras and tracking", "cloth/hair/crowd/volumetric simulation", "instancing/LOD/lazy loading", "multilayer OpenEXR", "Cryptomatte", "ACEScg/OCIO", "cinematic compositing", "OTIO editorial interchange"),
    "wardrobe": ("OpenUSD wardrobe variant sets", "cloth simulation cache and invalidation", "modular rig sockets and bone binding", "shader and texture overrides", "seeded crowd wardrobe randomization", "consented body scan and digital tailoring", "garment fit and collision validation", "parametric body and garment retargeting", "non-destructive wardrobe swaps", "layered material and weathering overrides", "hybrid skinning and cloth physics zones", "Alembic/USD geometry cache baking", "collision proxy envelopes", "shot-level wardrobe continuity locks", "automated lookdev and clipping QA", "lookdev turntables and continuity renders", "script breakdown and costume change tags", "digital lookbook and virtual closet", "barcode inventory and optional RFID", "continuity photo comparison", "authorized stunt/digital double garment matching", "restricted actor measurements and allergy records", "rental kit and box inventory", "P-card and receipt OCR with line-item coding", "costume rental aging and late fee alerts", "contract-specific union allowance and meal penalty estimates", "budget-limited approvals and petty cash reconciliation", "per-character and episode cost rollups", "wrap inventory disposition and asset credits"),
    "editorial": ("Avid Media Composer/NEXIS and Premiere/Frame.io workflow benchmarks", "DaVinci Resolve Studio and FilmLight Baselight grading benchmarks", "Colorfront transcoder and on-set dailies workflow", "Nuke Studio/Hiero conform and VFX turnover workflow", "OpenTimelineIO canonical edit interchange", "EDL/XML/AAF adapter round-trip validation", "local shared media bins and versioned picture lock", "transcript-driven evidence-first multicamera assembly", "proxy creation and frame-accurate relinking", "automated dailies and timecoded review", "VFX pull lists and conform reports", "story reel to final cut conform and frame-level reconciliation", "pacing rhythm and transition polish", "J/L cuts with source context preserved", "VFX and compositing integration", "Flow Production Tracking/ShotGrid-style shared SQLite ledger", "FFmpeg/ffprobe/MediaInfo automated transcode and metadata QC", "Blender compositor and OpenColorIO/ACES finishing handoff", "local multitrack audio and Pro Tools-style stem turnover", "optional licensed Dolby Atmos delivery only", "Aspera/Signiant-style resumable checksum-verified transfers", "versioned archive and restore verification; optional existing LTO hardware", "TPN-inspired access controls and audit logs without certification claims", "local-only execution and commercial-license preflight"),
    "finishing": ("evidence zoom/Ken Burns", "spatial Foley", "sub-bass/heartbeat tension", "bleach bypass/noir", "labeled VHS/CCTV/dashcam recreations", "35mm grain/halation", "dialogue/music/effects stems", "ACES managed primary shot matching", "creative look LUTs and controlled halation", "secondary relighting and tracked power-window style masks", "dialogue cleanup and room-tone continuity", "Foley and environmental layering", "delivery-profile two-pass loudness normalization and true-peak limiting", "Audacity and Ardour optional local audio workstations", "DaVinci Resolve free optional manual color workstation; no Studio-only dependencies", "FFmpeg and MediaInfo CLI finishing verification", "ProRes HQ/textless masters", "festival delivery", "broadcast loudness and true peak", "optional licensed Atmos"),
    "broadcast": ("live multicam/graphics", "SMPTE timecode", "title/action safe guides", "CEA-608/708 captions", "IMF packaging", "black/frozen frame and audio QC", "Rec.709 SDR QC", "multiformat transcode", "HLS ABR", "continuous scheduled playout"),
    "delivery_compliance": ("Netflix Post Technology Alliance and title-specific delivery requirements", "Amazon Prime Video Direct and Video Central delivery", "Apple TV transactional/subscription specifications", "SMPTE ST 2067 IMF application validation", "AS-11 DPP packaging", "CableLabs VOD/ADI", "ITU-R BS.1770 measurement", "EBU R128", "Dolby Atmos and surround channel mapping", "ACES color pipeline", "ITU-R BT.1702 PSE testing", "timed text WebVTT/TTML and captions", "audio description track QC", "TPN content security assessment", "automated technical QC", "independent autonomous eyes/ears QC", "full-runtime perceptual coverage", "lip-sync and active-speaker verification", "voice naturalness and identity QC", "visual continuity and caption accuracy", "bounded repair/retest", "human review only where external delivery requires it"),
    "social": ("hook and clip mining", "9:16 reframing", "A/B thumbnails", "evidence carousel", "SEO/copy packages", "multi-clip chapters", "YouTube timestamps", "community polls/theory debates", "local comment response drafts", "trending radar", "analytics feedback", "Sprout Social/Hootsuite/Sprinklr/Buffer/Later/Agorapulse and Brandwatch workflow benchmarks", "Manychat/Respond.io community inbox benchmarks", "Postiz/Mixpost self-hosted scheduler candidates subject to license and API availability", "n8n self-hosted optional orchestration adapter; existing DAG remains authoritative", "Make/Zapier benchmark only; no paid execution", "official platform APIs and OAuth only", "unified release calendar and channel-specific content queue", "YouTube Studio moderation and channel filters", "local Ollama response drafting and Whisper transcript indexing", "explicit approval state for public posts and sensitive replies", "pre-release legal and technical clearance bound to publication asset checksum", "platform API quota and app review preflight", "idempotent publication receipts and duplicate prevention", "cross-platform engagement analytics and social listening via authorized data", "fail closed when free API access or required permission is unavailable"),
    "operations": ("single-screen Mac/iPad control deck", "closed-loop state machine", "DAG dependencies", "bounded self-healing retries", "watch-folder/scheduler", "zero-paid-credit router", "8GB telemetry guardrails", "SHA-256 asset deduplication", "SQLite production ledger", "visual regression", "checkpoint recovery"),
    "showrunning": ("executive showrunner, case priority and episode milestone ownership", "graph story bible and semantic continuity checks", "structured beat sheets and scene breakdown", "runtime and dialogue pacing estimates and measured table reads", "B-story and screen-time tracking", "source-linked local RAG, version diffs and canon snapshots", "emotion and gaze cues, canon cross-media IDs"),
    "music_sound": ("adaptive music stems and licensed cue library", "geometry-derived room reverb and procedural ambience", "foot-contact Foley, breath cleanup and dialogue isolation", "UVR5 candidate and FFmpeg DSP baseline", "profile-specific loudness and true peak, stereo/mono phase QC", "M&E stems and spatial panning; Atmos only with cleared tooling", "cue sheet timestamps, audio search and validated witness anonymization"),
    "cybersecurity": ("least-privilege agent and MCP tool allowlists", "FileVault status and secret scanning without printing secrets", "local model sandbox, outbound policy and isolated render workers", "SHA-256 integrity and append-only audit trail with external anchoring", "recipient-specific review overlays and derivative metadata scrubbing", "dependency and vulnerability scan; no TPN certification claim"),
    "business_affairs": ("chain of title and license ledger, territory and expiry rules", "E&O audit packet and release tracking", "ad cue planning, advertiser suitability and sponsorship disclosure", "royalty and recoupment ledger, monetization metadata", "Content ID eligibility and official API checks", "licensing and merchandising proposals, no automatic contracts"),
    "digital_archives": ("cloud-first content-addressed asset catalog and SHA-256 readback", "OpenUSD references, binary versioning, provenance sidecars", "semantic retrieval, thumbnails, turntables, proxy and LOD generation", "dependency resolution, restore tests and explicit color tags", "PAR2 candidate and archive retention; no destructive cleanup of evidence or masters"),
    "art_direction": ("master colorscript, moodboards and production design", "procedural environments and modular kitbashing", "PBR texture synthesis, weathering and calibration", "scale, proportion and polygon budget validation", "approved turnaround references, USD prop variants, IES fixtures", "camera-aware set dressing with reproducible seeds"),
    "talent_management": ("approved voice and character identity registry and consent", "casting, auditions, line reads and ADR cue sheets", "motion retargeting, facial rig calibration and expression stress tests", "digital double consent, role-specific voice locks, no silent substitutions", "screen time and contract-specific residual tracking"),
    "localization": ("Whisper.cpp time-aligned transcription and subtitle export", "Argos Translate candidate and glossary-bound contextual translation", "reading speed, SDH speaker and sound labels, TTML/IMSC and WebVTT", "authorized dubbing and lip-sync retiming, M&E tracks", "audio description gaps, contrast and safe area checks, PSE profile validation", "textless masters and interpreter picture-in-picture layout"),
    "research_development": ("OpenClaw, MCP, Aider and Cline candidate evaluation with least privilege", "Ollama and existing DAG baseline; n8n adapter not duplicate scheduler", "ComfyUI, BlenderMCP, TripoSR, InstantMesh, ControlNet and IP-Adapter candidates", "Kokoro/Piper approved voice adapters, Rhubarb, Whisper.cpp and UVR5", "OpenTimelineIO, FFmpeg and local RAG continuity keeper", "isolated benchmark golden scenes, SSIM and perceptual visual diffs", "license, model hashes, dependency pinning, latency, memory and thermal profiling", "round-trip interchange, soak tests, rollback before promotion", "Wan 2.2, HunyuanVideo 1.5 and LTX open-weight candidates; variant-specific licensing and GPU preflight", "Seedance, Higgsfield, Chaos Arena, Pixotope and Invideo commercial benchmarks; unverified MiniMax and OpenMontage/Pixelle candidates not assumed available", "reference-driven motion and persistent shot manifest"),
    "render_engineering": ("headless Blender and ComfyUI job adapter with real resource preflight", "frame-level checkpointing, retries and resumable verified cloud transfer", "Metal GPU and adaptive sampling, OIDN auxiliary passes", "Draco/KTX2 compression, Cryptomatte/EXR passes, scene validation", "VideoToolbox hardware encode when supported; actual codec validation", "per-job disk and memory budgets, no paid fallback"),
    "executive_command": ("owner-controlled autonomous COO and department lead routing", "dependency-aware production scheduling, critical path and readiness", "daily dailies, blocker report and throughput-based estimates", "approval history, rollback and immutable version references", "Mac/iPad dashboard and zero-credit budget status"),
    "public_relations": ("press kits, factual claim dossiers and approved brand voice", "complaint and correction intake, crisis severity and escalation", "right-of-reply and holding statement drafts; no automated public claims", "embargo tracking, AI disclosures, release-day coordination", "authorized RSS listening and festival submission preflight"),
    "audience_relations": ("unified comment and viewer-request inbox using official APIs", "feedback categorization, moderation and correction routing", "approved public responses; no fabricated engagement", "accessibility complaints and case suggestion backlog", "privacy-conscious audience trend reports"),
    "digital_facilities": ("non-destructive disk, cache and system health inventory", "orphan candidate report; only explicitly disposable verified scratch may be reclaimed", "worker health and restart recovery without killing unrelated processes", "backup verification and recoverability, no deletion of originals"),
    "production_finance": ("zero paid credit enforcement and deny-by-default spending", "expense and receipt ledger, cost attribution and budget forecasts", "revenue reconciliation, tax export and sponsor income tracking", "no automatic purchases, contracts or financial transfers"),
    "internal_audit": ("independent evidence-backed department completion receipts", "risk register and exception handling, rights and privacy verification", "dependency graph and production gate integrity tests", "no capability marked verified merely because registered", "audit evidence retention and release block for unresolved critical defects"),
    "independent_qa": ("independent technical and perceptual test coverage", "actual master stream, duration, checksum, black/frozen frame and audio checks", "lip-sync, identity, captions, source accuracy and temporal continuity inspection", "bounded repair retries and revalidation; unresolved defects block release"),
    "subscriber_lifecycle": ("consented first-party subscriber ledger and opt-out suppression", "aggregate audience acquisition and cohort retention analytics from authorized platform exports", "DuckDB/Python optional analytics; SQLite standard-library baseline", "consent-scoped lifecycle messaging drafts and frequency limits; Listmonk/Unomi optional license-reviewed candidates", "aggregate streaming QoE and engagement telemetry; no cross-device identity tracking without consent", "unsubscribe and cancellation respected; no automated payment retries or ad purchases", "Salesforce Media Cloud, Adobe Experience Platform, Braze, Snowflake, Databricks, Stripe, Conviva and Qualtrics benchmarks only", "paid programmatic ad exchanges and commercial attribution services disabled by default"),
    "executive_correspondence": ("central press and complaint case ledger with status, priority, SLA and source references", "Ollama-assisted draft replies routed to authorized approval; no autonomous external sending", "RSS-based licensed news digest and official-source attribution", "Chatwoot, FreshRSS and Miniflux optional self-hosted candidates; no paid dependencies", "Sprinklr, ServiceNow, Meltwater, CisionOne, Factiva, LexisNexis and Onclusive benchmark workflows", "privacy-preserving correspondence access, retention, audit log and crisis escalation"),
    "zero_dollar_commerce": ("Whisper.cpp and FFmpeg source-linked vertical hook extraction", "Ollama SEO titles descriptions tags and verified chapter markers", "ComfyUI/Pillow thumbnail variants and organic performance comparisons", "Postiz/Mixpost official OAuth organic queue, quota and permission preflight", "n8n keyword-triggered reply drafts with consent and rate limits", "Listmonk opt-in release newsletter drafts and unsubscribe suppression", "organic podcast and press outreach research and draft pitches", "deny-by-default paid-ad connector and billing actions; do not block legitimate platform domains", "Medusa.js/Saleor optional license-reviewed storefront candidates", "Astro/Hugo or static HTML local catalog with no automatic deployment or checkout", "Blender CLI product turntables and merch previews", "SHA-256 digital download product package and rights manifest", "SQLite SKU variant and bundle catalog", "grounded product copy and accessible image descriptions", "GIMP/ImageMagick print-on-demand mockup candidates; no fulfillment commitment", "no paid listing or subscription configuration policy validation", "DuckDB/pandas optional aggregate commerce analytics", "hledger/Beancount double-entry accounting candidates", "Umami/Matomo privacy-first analytics candidates; consent and retention preflight", "standardized UTM links without personal identifiers", "aggregate SKU sales and interest metrics", "monthly CSV tax and royalty reconciliation exports", "zero financial commitment gate with no auto purchases or contract renewals", "media-kit and rate-card drafts based on verified metrics", "brand-fit prospect notes and sponsorship CRM", "personalized sponsorship pitch drafts with no automated sending", "host-read script drafts and deliverable tracking", "sponsor status and renewal windows", "FTC disclosure cue review and platform advertiser suitability checks; not certification", "manual approval required for outreach, public listings, financial commitments and sponsorship agreements"),
    "executive_mission_control": ("owner-authorized production-only preview feeds and OBS multiview candidate; no personal screen, camera or microphone monitoring", "private authenticated Mac/iPad executive dashboard with read-only default access and no public exposure", "Sohonet ClearView Flex, Evercast, Teradek, Moxion and QTAKE commercial benchmarks only", "Kitsu/Flow Production Tracking/ftrack-style episode-shot-asset status matrix using existing SQLite ledger", "Frame.io and SyncSketch-style versioned dailies and frame annotations", "OpenCue optional farm adapter; existing render queue authoritative", "FastAPI WebSocket or SSE job progress with sanitized structured logs and rate limits", "Grafana/Prometheus optional metrics export; lightweight local disk, memory and worker telemetry baseline", "Git revision tracking, scoped access audit records, screener watermark and TPN-inspired controls without certification claims", "verified render receipts and actual preview timestamps; distinguish live, stale, missing and synthetic test media", "no automatic installation of always-on services or unauthorized camera capture; zero paid credits"),
    "executive_office": ("owner-directed chief of staff and prioritized task routing via existing DAG; CrewAI/LangGraph/OpenClaw optional sandboxed candidates", "calendar focus blocks and meeting proposals only with authorized calendar access; no unsolicited rescheduling", "authorized inbox triage and draft replies; no automatic sending", "daily executive briefing from verified studio receipts and authorized RSS sources", "consented meeting and voice memo transcription; never silently join or record calls", "local project memory and decision vault with source provenance and least-privilege access", "voice-to-task capture and owner review for consequential actions", "delegation, deadlines, blockers and overdue task tracking", "travel and call-sheet drafts from authorized itinerary information; no bookings or spending", "optional personal wellness data kept outside production and accessed only with explicit consent", "privacy removal request drafts, secure communications and impersonation reports; no automated takedowns", "local Ollama, Whisper.cpp, SQLite and Markdown baseline; commercial executive assistants benchmarks only"),
    "trend_newsroom": ("existing daily Trend Radar as authoritative scheduler; no duplicate recurring process", "public official feeds, licensed RSS and permitted docket change monitoring with rate limits", "FreshRSS, Miniflux, NetNewsWire and Changedetection.io candidate adapters", "Superdesk editorial queue and Kordiam calendar benchmarks", "aggregate Google Trends and authorized platform analytics, source-date and freshness checks", "local topic clustering, trend velocity from observed data, uncertainty and source diversity", "Meltwater, Onclusive, Talkwalker, Critical Mention, CisionOne, Profound, Exploding Topics, Glimpse, BuzzSumo, SparkToro, Feedly, Semrush and AnswerThePublic benchmarks only", "Google Pinpoint optional authorized cloud research tool; not local offline indexing", "daily executive pitch dossier with verified sources, rights flags and editorial relevance; no fabricated trends", "local RAG document vault and deduplicated story pitches routed to showrunning"),
    "creative_luxuries": ("non-destructive camera reshoots from approved scene versions; revisions invalidate dependent picture locks", "real-time virtual scouting and time-of-day/weather variants", "seeded crowds, safe fictional stunt simulation and configurable nonphysical camera moves", "wardrobe look trials and micro-expression/eyeline revision layers", "dialogue restoration and adaptive original or licensed score stems", "era-specific procedural sets and frame-accurate continuity checks", "physical lens emulation, ACES/OCIO finishing and verified shot manifests", "authorized multilingual dubbing and 16:9/9:16/1:1 reframing", "verified derivative redaction and private mission control", "festival and broadcast profile QC reports, not formal certification", "searchable story bible and source-linked lore vault", "zero paid credits, no paid fallback; hardware and available cloud capacity remain finite"),
}

DEPENDENCIES = {
    "creative_luxuries": ("virtual_production", "music_sound", "localization", "executive_mission_control", "art_direction"),
    "trend_newsroom": ("investigation", "research_development"),
    "executive_office": ("executive_command", "executive_correspondence", "cybersecurity"),
    "executive_mission_control": ("executive_command", "render_engineering", "digital_facilities", "cybersecurity"),
    "zero_dollar_commerce": ("subscriber_lifecycle", "production_finance", "public_relations"),
    "executive_correspondence": ("public_relations", "cybersecurity"),
    "subscriber_lifecycle": ("audience_relations", "production_finance"),
    "independent_qa": ("localization", "finishing"),
    "internal_audit": ("delivery_compliance", "production_finance", "independent_qa"),
    "production_finance": ("business_affairs",),
    "digital_facilities": ("cybersecurity",),
    "audience_relations": ("social", "public_relations"),
    "public_relations": ("legal",),
    "executive_command": (),
    "render_engineering": ("research_development", "digital_archives"),
    "research_development": ("cybersecurity",),
    "localization": ("finishing",),
    "talent_management": ("performance", "legal"),
    "art_direction": ("showrunning", "digital_archives"),
    "digital_archives": ("cybersecurity",),
    "business_affairs": ("legal",),
    "cybersecurity": (),
    "music_sound": ("performance", "editorial"),
    "showrunning": ("writing", "legal"),
    "investigation": (), "press_desk": ("investigation",),
    "writing": ("investigation", "press_desk"),
    "legal": ("writing", "press_desk"),
    "performance": ("legal",),
    "wardrobe": ("writing", "legal"),
    "facial_animation": ("performance", "legal"),
    "cinematography": ("writing", "performance"),
    "digital_humans": ("performance", "facial_animation", "wardrobe", "legal"),
    "volumetric_realism": ("digital_humans", "cinematography"),
    "virtual_production": ("performance", "wardrobe", "cinematography", "facial_animation", "digital_humans", "volumetric_realism"),
    "editorial": ("virtual_production", "legal"),
    "finishing": ("editorial",),
    "broadcast": ("finishing",),
    "delivery_compliance": ("broadcast",),
    "social": ("delivery_compliance",),
}
def inventory():
    return {"schema_version": 1, "paid_credits_allowed": False,
            "departments": [{"id": key, "capabilities": [
                {"name": name, "status": "UNVERIFIED"} for name in values],
                "depends_on": list(DEPENDENCIES.get(key, ()))} for key, values in DEPARTMENTS.items()]}

def sha256_file(path):
    with Path(path).open("rb") as handle:
        digest = hashlib.sha256()
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def media_proof(path, minimum_seconds=0.0, expected_sha256=None):
    """Require actual audio/video streams and positive finite duration; hash actual bytes.
    This is technical proof only, not legal clearance or a perceptual quality score.
    """
    p = Path(path).expanduser().resolve()
    if not p.is_file() or p.stat().st_size == 0:
        raise ValueError("Missing or empty media")
    if not math.isfinite(minimum_seconds) or minimum_seconds < 0:
        raise ValueError("Invalid runtime floor")
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe unavailable")
    before = p.stat()
    digest = sha256_file(p)
    result = subprocess.run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)],
                            check=True, capture_output=True, text=True, timeout=120)
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video = [s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic") and s.get("width", 0) > 0 and s.get("height", 0) > 0]
    audio = [s for s in streams if s.get("codec_type") == "audio" and int(s.get("channels", 0)) > 0]
    duration = float(data.get("format", {}).get("duration", 0))
    if not video or not audio or not math.isfinite(duration) or duration <= 0 or duration < minimum_seconds:
        raise ValueError("Missing required streams or invalid/short duration")
    after = p.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns) or sha256_file(p) != digest:
        raise ValueError("Media changed during verification")
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError("SHA-256 mismatch")
    return {"path": str(p), "sha256": digest, "bytes": after.st_size, "duration_seconds": duration,
            "video_streams": len(video), "audio_streams": len(audio), "status": "TECHNICAL_PROOF_ONLY"}

def write_media_receipt(path, receipt, minimum_seconds=0.0):
    target = Path(receipt).expanduser().resolve()
    if target == Path(path).expanduser().resolve():
        raise ValueError("Receipt cannot overwrite media")
    proof = media_proof(path, minimum_seconds)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=target.parent, prefix=".receipt-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(proof, out, indent=2, allow_nan=False)
            out.flush()
            os.fsync(out.fileno())
        os.replace(name, target)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    saved = json.loads(target.read_text(encoding="utf-8"))
    media_proof(path, minimum_seconds, saved["sha256"])
    return saved

def exact_statement(document, quote, source_url, agency, date):
    """A verified excerpt is not verification of its underlying allegation."""
    if not all(isinstance(v, str) and v.strip() for v in (document, quote, source_url, agency, date)):
        raise ValueError("Incomplete statement provenance")
    offset = document.find(quote)
    if offset < 0:
        raise ValueError("Quote not present verbatim in source")
    return {"quote": quote, "source_url": source_url, "agency": agency, "date": date,
            "character_offset": offset, "source_text_sha256": hashlib.sha256(document.encode()).hexdigest(),
            "classification": "ATTRIBUTED_CLAIM", "underlying_claim_verified": False}

def youtube_chapters(entries, duration_seconds):
    """Validate actual timeline markers; never invent timestamps."""
    if not math.isfinite(duration_seconds) or duration_seconds <= 0 or len(entries) < 3:
        raise ValueError("Insufficient chapter markers or invalid duration")
    lines, last = [], None
    for seconds, title in entries:
        if type(seconds) is not int or not isinstance(title, str) or not title.strip() or "\n" in title or "\r" in title:
            raise ValueError("Invalid chapter")
        if (last is None and seconds != 0) or (last is not None and seconds - last < 10) or seconds >= duration_seconds:
            raise ValueError("Chapter timestamps are not valid")
        h, rem = divmod(seconds, 3600)
        m, s = divmod(rem, 60)
        lines.append((f"{h}:{m:02}:{s:02}" if h else f"{m:02}:{s:02}") + " " + title.strip())
        last = seconds
    if duration_seconds - last < 10:
        raise ValueError("Final chapter shorter than ten seconds")
    return "\n".join(lines)

if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2))
