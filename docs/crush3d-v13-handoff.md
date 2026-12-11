# CrUsH-3d × V13.6: animation handoff (experimental)

This branch preserves the existing production pipeline. V13.6 queues measured
short host exchanges after its approved local narration stage when
`CRUSH3D_SHARED_ROOT` points to the synchronized, private CrUsH-3d Drive folder.
The worker runs in the restored Colab runtime using the same folder, approved
preset and the measured frame rate of an approved test render.

- The pinned wardrobe set must include the approved reference stills for each host.
- Exact generated voice parts of any positive measured duration are staged with checksums, episode,
  scene, turn, speaker, direction and reference. No automatic truncation; runtime failures are reported.
- The existing private production render does not wait for the animation worker.
- The worker processes a bounded batch of pending jobs per invocation and saves a private review
  MP4, log and receipt. Source audio remains in V13; do not duplicate it.
- Returned footage must be reviewed for identity, outfit, eye line, lip sync and
  duration before editor placement. A separate return command now places reviewed
  shots over their matching muted narration visuals in a new private edit.
- Keep the original V2 manual studio available. No existing assets are overwritten,
  and nothing is published automatically.

The Mac and Colab must see the same private folder; environment configuration
and the real GPU acceptance test are still required. The worker assumes the
approved V2 settings file is a JSON object compatible with wgp.py --process.
Do not use this branch for release until that compatibility is verified.

Example worker command (run from a checkout of this branch on the restored Colab
runtime; substitute the actual approved FPS):

    python crushd_animation_handoff.py --shared-root /content/drive/MyDrive/CrUsH-3d --engine /content/Wan2GP --preset /content/drive/MyDrive/CrUsH-3d/Animation_Engine/Approved_Fast_Preset.json --fps <approved-fps>

The internal legacy filenames remain unchanged for compatibility.

## Return path

The private Drive root `CrUsH-3d` was located (folder ID
`1CJ_c7xlMCdfwCaUgB4VCjkI0CyP1In9r`). The exact Mac mount path and Colab
preset filename have not been verified; the earlier example is illustrative only.

After watching an actual generated shot, an authorized reviewer can record
private visual approval with `crushd_animation_return.py approve` and the
job directory plus `--watched-and-verified`. The command binds the approval
to the exact video hash. It does not authorize public release.

The `assemble` subcommand accepts the existing private review project,
the shared root and a NEW destination directory. It matches scene, turn,
part, speaker, script hash, narration-file hash and approved reference hash.
It replaces only contiguous muted narration visuals, copies the approved
animation locally and preserves captions, evidence playback and narration.
Missing or mismatched shots stay on the previous edit. No original project
is overwritten. This is a separate invocation, not yet an automatic watcher.

Focused tests: `python -m unittest discover -s tests -p test_crushd_animation_return.py`.
The tests and GPU worker have not been executed in the actual studio runtime.

## Independent production blocker

The source-first batch route now proceeds from the saved evidence timeline
to source-linked measured host bridges and a private rough cut, when
freshness checks allow. Missing animated performances are labeled private
stand-ins. The legacy narration-first format is not substituted for a
fresh assignment with no qualifying original-recording candidates. The
full Mac render, editorial acceptance and GPU tests remain pending.

## Source-linked visual fallback

The director now supports a bounded generic illustration request (silhouette,
courtroom, corridor, interview, records, street). The private source-first
assembler checks the scene's cited URLs and retrieved text, gives corresponding
original evidence precedence, and may use one 3–12 second illustrative cutaway
under an existing measured narration part. The Pillow/FFmpeg renderer burns
ILLUSTRATION - NOT ACTUAL FOOTAGE into the image before animating the camera,
outputs silent video, decodes it and records its hash. No witness dialogue,
incident-specific action or identity is synthesized by this fallback. The
animation return path protects these intentional cutaways. An unsupported
request or render failure retains the private host visual and is reported.

This is generic moving illustration, not a verified literal reenactment.
Specific reenactments require documented actions, independent editorial review,
a labeled depiction and a tested non-host generative worker. The host-speaking
Colab worker is not yet that worker. These requirements remain open.

A local isolated FFmpeg smoke test of the same neutral silhouette and zoompan
settings produced a silent 1920x1080, 30 fps, 90-frame, 3-second MP4 and decoded
successfully. That is not a Mac/Colab integration test or a full episode test.

## Independent animation access (required architecture)

CrUsH-3d is a standalone engine, not embedded permanently inside V13.6.
The existing private Drive Animation_Studio_V2.py, approved preset, checkpoints,
LoRAs and finished animations are preserved unchanged. The saved V2 script was
previously reported as capped at 12 seconds; its current contents could not be
retrieved from Drive in this pass. The 31.45-second input was tested as an
8-second excerpt; a full-length render has not been confirmed.

The new independent entry point `crushd_standalone_animation.py` prepares an
animation with a user-selected reference image, audio and direction without
requiring a V13 episode. Omitting --seconds requests the entire recording.
Full mode has no fixed application-level duration cap. GPU memory, model
sliding-window support, free runtime availability and storage remain real
limits. The existing approved worker is reused, not a paid API. The worker
now accepts any positive finite measured duration, with an optional explicit
runtime bound (--max-seconds for the documentary queue). Long output must be
validated against its audio duration. No long GPU render was executed here.

The separate --mini mode restricts requested duration to 30 seconds and uses
its own Detective_Mini_Jobs directory. It is a backend entry point intended
for the Detective Terminal evidence-to-clip UI, not a deployed UI integration.
Full mode writes Standalone_Jobs; V13 writes Director_Queue. Neither owns or
restricts the other. The legacy paid LTX desktop adapter has its own provider
limits and is not the standalone free engine. Do not overwrite the existing
working Colab notebook/script until compatibility is tested.

## Finishing and operations status

Private source-first render now invokes the finishing package, which binds
the exact video hash, measured technical QC, captions, asset and scene
fingerprints, caption privacy leads, review template and derivative plans.
It does not perform face/plate recognition or clear privacy, export final
derivatives or authorize release. The legal desk provides all fourteen
review lanes, exact retrieved-text offsets, five segment candidates and
additional acquisition lanes for defense, prosecution and status records.
It does not independently verify legal claims. The local operations
SQLite queue and runner support private assignment deduplication, priority,
pause, a single live lease and held expired jobs. No continuous scheduler
or external department actions are activated by these additions.

The integration branch's existing regression workflow completed 302 tests
successfully on commit ab8372fea1a8fd09e0756ca14e9dc9e6779f2907 (run
47781942103). Later queue and catalog changes require their own run.
A Linux unit test is not a Mac Swift, MLX or Colab GPU acceptance test.
Current installed Swift launcher sources are still not available here.
No full episode or final public release was produced by these changes.
