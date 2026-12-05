# Product

<!-- impeccable:product-schema 1 -->

## Platform

macOS-first desktop application built with Python and PyQt6.

## Users

The primary user is a YouTube documentary creator researching cases and producing sourced, evidence-led episodes. They use the studio to move from case leads and public records toward a reviewed episode blueprint and, later, a finished video.

## Product Purpose

YouTube Production Studio supports case research, source and claim tracking, timed episode planning, narration preparation, media review, and video production in one desktop workflow. Success is a reviewable episode package whose claims, evidence, timing, media provenance, and rights status are visible before publication.

## Positioning

The studio connects case research and production planning: tracker leads and public-source findings feed a source ledger, verification checklist, timed scenes, narration cues, and a portable blueprint. It is a production aid, not an authority that independently verifies claims, clears rights, or approves publication.

## Operating Context

- Case ideas and leads may come from a Google Sheets tracker, MuckRock, Internet Archive, DocumentCloud, GDELT, and manually supplied court, agency, or other source links.
- The creator reviews primary records, source citations, claims, rights, attribution, narration, and scene timing before rendering or publishing.
- CapCut is part of the narration workflow; the studio exports narration text and can align imported scene clips.
- Episode projects contain research records and production assets. Google Drive archiving and YouTube upload are separate from draft research compilation.

## Capabilities and Constraints

- A case-tracker action can search public sources, process tracker-provided links, and compile an unverified timed draft blueprint.
- Tracker entries and search results are leads, not proof. Claims remain unverified until reviewed against evidence.
- Public availability does not establish permission to reuse footage. Media use requires an appropriate rights basis and attribution; the studio does not infer clearance from a citation.
- Research compilation does not download media, render a finished episode, or publish to YouTube.
- AI drafting depends on a configured provider or local model. A template fallback is not generative AI or fact-checked reporting.
- Consumer AI subscriptions do not necessarily include API access. Provider choice and credentials remain configurable rather than assumed.
- Final rendering, archiving, cleanup, and upload require separate review and user actions.

## Brand Commitments

- Use the JiN:X'd brand mark consistently on episodes.
- Preserve the creator's requested documentary narration identity: the same CapCut narrator, described as a warm, dad-like voice, with `///` pacing cues.

## Evidence on Hand

- `README.md` documents the current workflows, setup, source integrations, rights checks, AI options, blueprint export, archive, and release boundaries.
- `case_tracker_ui.py` implements the case picker, tracker details, research-and-compile action, claim verification controls, and checklist.
- `app.py` connects tracker actions to project creation, research, script-template, and timeline-card workflows.
- `ui.py` implements the production workspace and dark Qt stylesheet.
- No independent rights clearance, legal review, or factual verification is established by the application itself; those remain creator responsibilities.

## Product Principles

1. Keep the chain from research lead to source, claim, scene, and production asset traceable.
2. Make uncertainty visible; never present a lead or generated draft as verified fact.
3. Keep rights, attribution, and publication decisions explicit and user-controlled.
4. Separate research compilation from media acquisition, rendering, archiving cleanup, and public release.
5. Support a complete production workflow without implying that automation replaces editorial review.
