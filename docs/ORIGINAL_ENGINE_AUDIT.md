# Original-engine integration audit

Compared main dea85262e6b60f2c2eb79940a8a4285ad2a4a6ee with repair head 66b200519555047727bd15db1001500e306d35b3.
32 commits ahead, no deleted tracked files. All named production functions from the nine modified
production Python modules remain. Line-level comparison: research.py +138/-37; source_research.py
+159/-15; jinxd_production.py +144/-23; project_manager.py +51/-20 (newline accounting differs
from GitHub stats by one); render.py +161/-107; blueprint.py +16/-4; drive_archive.py +4/-2;
app.py +6/-0; ui.py +399/-42. Most removals replace old prompt, fixed host insertion, opaque
HUD, clip-from-zero, stale-audio behavior, automatic paid fallback or cleanup. Original V10
assembler, narration.py, subtitles.py, publication gate and uploader are byte-identical.
No whole-file deletion in these commits; this does not prove preservation of all behavior.

Original Drive library recovered:
- jinxd_construction_agent_v13_hardened.py: 4314 lines. v133_find_source_leads, run_live_episode,
  v133_evidence_quotes, v133_auto_generate_episode_voiceovers, v133_plan_cuts.
- studio_runtime.py: 398 lines. gather_sources, probe_video, run_watched and staged checkpoints.
- runway_narration.py: 485 lines. generate_batch_clones and original role reference samples.
- faster_whisper_runner.py: 105 lines. Local transcription and coverage receipt.
- jinxed_evidence_builder.py: 645 lines. Evidence image, transparent lower-third, rough cut.
- rebuild_ep01_v136.py: 921 lines. Episode-specific V13.6 implementation (not generic).
- jinxd_master_autopilot.py: 504 lines. Build/QA/tracker/publisher orchestration.
- assemble_all_episodes_v13.py: 1087 lines.
- Later Library batch repair, 15-slot autopilot, discovery/progress updates are separate publishing
  and release scripts, not the current GUI builder.

Do not run the old master autopilot indiscriminately. Its build_episode call omits required --live;
the old live pipeline pads a short plan with B-roll, has fixed episode-specific behavior and can
call cloud APIs. Those are not restored. Current branch intentionally keeps original media,
requires reviewed source rights and preserves the warning and transparent overlays.

## Build episode

Select a case and create its research draft. Click Build episode. This invokes the recovered
source-discovery and staging downloader, local Whisper and exact local cloned-host TTS, with
bounded downloads and preserved original files. No manual asset manifest is needed for the
automatically generated narration. The original modules are loaded from the local production
library or JINXD_LEGACY_SCRIPTS; no automatic paid fallback. Existing local model caches and
voice references are required. The source cache and timestamped build report are retained.

The transcript-based candidate cut planner works on actual measured source offsets and avoids
repeated intervals. Matching words are not proof of case identity. The render is a private
research review only; no public upload is triggered. Recognition/tribute visuals use source-described portrait leads or brief literal sourced excerpts, never automatically showing crime footage. A shortage still holds the render. Distinct transcript-supported evidence playback retains its original audio. Source match, rights, exact audio, caption and redaction
reviews remain release requirements. Automatic raw-audio editorial selection, multi-cut public
master assembly, full live feeds, public terminal and payment integration remain incomplete.

Preflight: python legacy_production_bridge.py --preflight
Run selected existing project: python legacy_production_bridge.py --project /path/to/project
No episode chosen or rendered by the audit itself.

The automatic continuation from a selected Radar case now runs the builder after drafting.
Downloaded candidates are registered as private, unverified assets in the original project.
Actual measured local narration supplies the private review timeline; original audio excerpts and
caption cues are derived from retrieved transcripts. This is not an editorial clearance or final release.

Additional pass: the builder searches all five configured record/news registries as well as the
original video-lead finder. Only matching case-title leads are appended; old project edits are retained.
The private render reports its measured runtime separately from the target. A shorter cut is not a
completed documentary. Generic new-case automatic builds also use staged local narration drafting.
