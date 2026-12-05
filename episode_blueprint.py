"""Editable episode-production blueprint templates for tracked cases."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlsplit

from case_tracker import CaseRecord


_EPISODE_ID = re.compile(r"EP-\d{2,3}\Z")
_URL = re.compile(r"""https?://[^\s"'<>]+""")


def _tracker_value(record: dict[str, str], key: str) -> str:
    return " ".join((record.get(key) or "").split()) or "[not supplied]"


def _literal(value: str) -> str:
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|>])", r"\\\1", value)


def _extract_urls(text: str, *, youtube_only: bool = False) -> list[str]:
    urls = []
    for candidate in _URL.findall(text):
        url = candidate.rstrip(".,;:!?)]}")
        try:
            parsed = urlsplit(url)
        except ValueError:
            continue
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            continue
        host = parsed.hostname.casefold()
        if youtube_only and host not in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"}:
            continue
        urls.append(url)
    return list(dict.fromkeys(urls))


def build_master_tracker_blueprint(record: dict[str, str]) -> str:
    """Create an explicitly unverified draft from one master-tracker row."""
    episode_id = _tracker_value(record, "Episode_ID")
    title = _tracker_value(record, "Case_Name_And_Title")
    if not _EPISODE_ID.fullmatch(episode_id):
        raise ValueError(f"Invalid episode ID in master tracker: {episode_id}")
    if title == "[not supplied]":
        raise ValueError(f"Missing case title for {episode_id}")

    video_label = _literal(_tracker_value(record, "Primary_Video_Source"))
    records_label = _literal(_tracker_value(record, "Primary_Docket_Or_Report_Source"))
    video_urls = _extract_urls(_tracker_value(record, "Primary_Video_Source"))
    video_urls.extend(
        url for url in _extract_urls(_tracker_value(record, "One_Click_yt_dlp_Command"), youtube_only=True)
        if url not in video_urls
    )
    records_urls = _extract_urls(_tracker_value(record, "Primary_Docket_Or_Report_Source"))
    video_references = "\n".join(f"- Research reference only: <{url}> — RIGHTS NOT REVIEWED" for url in video_urls)
    records_references = "\n".join(f"- Research reference only: <{url}> — RIGHTS NOT REVIEWED" for url in records_urls)

    def claim(field: str) -> str:
        return _literal(_tracker_value(record, field))

    return f"""# {episode_id} — {_literal(title)}

- Volume: {claim("Volume")}
- Jurisdiction / docket: {claim("Jurisdiction_And_Docket")}
- Status: RESEARCH DRAFT — every tracker statement below is unverified.

## Research leads — not established facts

- Official narrative claimed by tracker: {claim("Official_Narrative_Claim")}
- Video / forensic contradiction claimed by tracker: {claim("Video_Or_Forensic_Contradiction")}
- Legal outcome stated by tracker: {claim("Verified_Legal_Outcome")}

The tracker labels the outcome as verified, but this draft has not checked an original docket, ruling, or other primary record. Attribute each claim and verify it independently before scripting or publication.

## Source and rights ledger

| Source | Tracker-provided reference | Provenance / context | Reuse rights |
| --- | --- | --- | --- |
| Primary video | {video_label} | NOT REVIEWED | NOT REVIEWED |
| Docket / report | {records_label} | NOT REVIEWED | NOT REVIEWED |
{video_references or "- No machine-readable primary video URL is available in this row."}
{records_references or "- No machine-readable primary docket/report URL is available in this row."}

URLs are research references only; a link is not permission to download or republish. The tracker’s one-click downloader command was not included or executed. Do not use any footage until provenance, context, completeness, and reuse rights are documented.

## Timestamped scene / clip plan

No episode or source-media timestamps were supplied in the master tracker. Fill these only after reviewing authorized material.

| Episode time | Visual / source ID | Source in/out | Narration cue | Overlay | Citation / rights |
| --- | --- | --- | --- | --- | --- |
| 00:00–00:20 | [neutral title or cleared establishing shot] | [n/a] | Host 1: brief sourced orientation | [verified case ID/date only] | [citation; rights pending] |
| [time] | [primary record or authorized footage, source ID] | [HH:MM:SS–HH:MM:SS] | Host 2: identify what the source shows, without inference | [optional pointer; do not obscure evidence] | [page/timecode; rights pending] |
| [time] | [context, response, or second source ID] | [HH:MM:SS–HH:MM:SS] | Host 3: context, uncertainty, and relevant response | [optional] | [citation; rights pending] |
| [time] | [verified outcome from primary record] | [page / docket reference] | Minimal closing summary | [optional source citation] | [primary citation; rights pending] |

## Three-host narration cues

These are role placeholders, not approved narration or verified claims. Keep narration secondary to cleared footage and records.

- Host 1 — lead / orientation: [one concise, sourced setup; cite source and exact location]
- Host 2 — evidence / record: [describe what the authorized source directly shows; distinguish inference]
- Host 3 — context / uncertainty: [legal context, relevant responses, and unresolved questions]
- Every factual spoken line requires a source ID plus page, docket, or media timestamp.
- Tracker rundown and cue-sheet fields are not imported as narration; review them as unverified leads.

## Viewer advisories, overlays, captions, and platform review

- Tracker advisory (unverified; assess the final cut): {claim("Viewer_Advisories")}
- Final viewer warning and placement: [producer review required]
- Overlays: [timestamp, purpose, exact sourced text, and reviewer; omit if not needed]
- Captions: SRT; proofread against final audio, sync-check, and keep captions unobtrusive.
- YouTube age restriction, audience setting, and applicable disclosures: REVIEW REQUIRED against the finished video and current platform rules.
- Other platform warnings, age gates, and disclosure requirements: [review each platform].
- Title, thumbnail, and description sensitivity review: [pending].

## Local render and cleanup

- App renderer default: 1920×1080, 30 fps, H.264 video / AAC audio.
- Tracker render request (not a verified local capability): {claim("Netflix_Render_Specifications")}
- No Netflix-grade or 4K capability is implied; use higher output only if local tooling and source media support it.
- Narration synchronization / mix: [verify against final timeline].
- Cleanup defaults to OFF. If explicitly requested, remove generated intermediates only; never delete originals, case records, research, or this draft.
- No render, external publication, upload, or media download is performed by this blueprint generator.

## Verification checklist

- [ ] Locate and cite original court records / official documents.
- [ ] Verify all tracker claims; separate allegations, testimony, findings, and outcomes.
- [ ] Confirm source provenance, full context, timestamps, and reuse rights for each clip.
- [ ] Seek and fairly represent relevant responses.
- [ ] Review privacy, accuracy, warnings, captions, and platform-specific requirements.
- [ ] Obtain human editorial and rights approval before rendering or publishing.

## Remaining tracker references

- Tracker narration-sync note (unverified): {claim("Narration_Sync")}
- Tracker cue-sheet label (not fetched): {claim("V12_30s_Cue_Sheet_Link")}
- Open research questions / corrections: [add after primary-source review]
"""


def write_master_tracker_blueprint(record: dict[str, str], path: str | Path) -> Path:
    """Write a master-tracker draft without replacing an existing blueprint."""
    destination = Path(path)
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing episode blueprint: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(build_master_tracker_blueprint(record), encoding="utf-8")
    return destination


def build_episode_blueprint(case: CaseRecord) -> str:
    """Create a human-editable, rights-aware production blueprint."""
    return f"""# Episode Blueprint — {case.name}

- Case ID: {case.case_id}
- Category: {case.category or "[confirm]"}
- Jurisdiction: {case.jurisdiction or "[confirm]"}
- Production status: RESEARCH DRAFT — all tracker details are unverified
- Intended format: Jin-XD Productions

## Editorial and rights gates

- Treat tracker links and summaries as research references, not permission to download or republish.
- Do not use a clip until its original source, context, completeness, and reuse rights are documented.
- Work from producer-supplied/authorized files or material whose license permits this use; record the basis below.
- Verify allegations against primary records, distinguish allegations/testimony/findings, and seek relevant responses.
- Human accuracy, fairness, privacy, and rights review is required before render or publication.

## Source and rights ledger

Add one entry per source. A URL alone does not establish provenance or reuse permission.

### Tracker leads (unverified references only)

- Footage / court-cam lead: {case.footage_leads or "[none supplied]"}
- Records / FOIA lead: {case.records_leads or "[none supplied]"}

### Sources used

| Source ID | Original source / URL and access date | Material / timestamps | Provenance and context checked | Reuse basis / license | Rights status |
| --- | --- | --- | --- | --- | --- |
| S1 | [add source] | [describe] | [pending] | [permission / license / public-domain basis] | NOT REVIEWED |

## Timestamped scene and clip plan

Keep narration secondary to cleared source footage and records. Use exact source in/out points; do not imply an edit is continuous when it is not.

| Episode time | Visual / clip and source ID | Source in/out | Host cue (optional) | Overlay / caption | Claim citation and rights status |
| --- | --- | --- | --- | --- | --- |
| 00:00–00:20 | [establishing visual; cleared source or neutral title card] | [n/a] | Host 1: brief, sourced setup; keep concise | [case title / date, if verified] | [citation; pending] |
| [time] | [primary footage or record; source ID] | [HH:MM:SS–HH:MM:SS] | [Host 2: explain only what the record supports] | [optional pointer; do not obscure evidence] | [citation; rights pending] |
| [time] | [context / response; source ID] | [HH:MM:SS–HH:MM:SS] | [Host 3: context, uncertainty, or response] | [optional] | [citation; rights pending] |

## Three-host narration cues

Use the hosts' approved names/voices in the editor. These are cue slots, not generated or fact-checked narration.

- Host 1 — lead / orientation: [short sourced cue; target under 20 seconds]
- Host 2 — record / evidence: [briefly identify the document or footage; cite source and timestamp]
- Host 3 — context / uncertainty: [legal or factual context; include relevant response and unresolved questions]
- Narration balance: minimal transitions and context; let cleared footage and records carry the story.
- Every spoken factual claim must have a source ID and exact page, docket, or media timestamp.

## Overlays and accessibility

- Overlay plan: [timestamp, purpose, exact text, source, and reviewer; use only when it clarifies evidence]
- Avoid overlays that obscure, sensationalize, or imply facts not shown by the source.
- Captions: SRT, checked against final audio; unobtrusive placement and readable contrast.
- Caption-safe area / style: [confirm for each platform and aspect ratio].

## Content warnings and platform review

Assess the finished edit and each platform's current rules before upload; these fields are editorial prompts, not a platform compliance guarantee.

- Potential content: [violence / death / distressing footage / allegations / other / none after review]
- Viewer advisory wording and placement: [draft; review against final cut]
- YouTube age restriction: REVIEW REQUIRED — assess the actual finished video and current YouTube rules.
- YouTube audience setting (made for kids): REVIEW REQUIRED.
- Paid promotion / synthetic or altered media disclosures: REVIEW REQUIRED where applicable.
- Other platform-specific warnings, age gates, and disclosure fields: [list platform and decision].
- Title, description, thumbnail, and pinned-comment sensitivity review: [pending].

## Local render and caption settings

- Current renderer default: 1920×1080, 30 fps, H.264 video / AAC audio.
- Output profile: [confirm; higher resolutions are available only if supported by local source media and tooling].
- Narration/music balance and original-audio treatment: [review final mix].
- Captions: SRT generated locally; proofread and sync-check before delivery.
- No Netflix-grade or 4K capability is implied by this template.

## Cleanup and release checklist

- Cleanup default: OFF. If requested, remove generated temporary/render intermediates only.
- Never delete original source files, uploaded media, case records, research notes, or this blueprint.
- Confirm final edit, citations, rights, warnings/disclosures, captions, and human editorial review before publication.
- Publication/upload: manual action only; this blueprint does not publish or upload.

## Research notes and open questions

- Tracker narration angle (unverified): {case.narration_setup or "[none supplied]"}
- Tracker claim / contradiction (unverified; question to test, not a fact): {case.plot_twist or "[none supplied]"}
- Open questions: [add]
- Correction / update plan: [add]
"""


def write_episode_blueprint(case: CaseRecord, path: str | Path) -> Path:
    """Write a fresh blueprint to the supplied project path."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(build_episode_blueprint(case), encoding="utf-8")
    return destination
