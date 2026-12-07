# CrUsH-3d × V13.6: animation handoff (experimental)

This branch preserves the existing production pipeline. V13.6 queues measured
short host exchanges after its approved local narration stage when
`CRUSH3D_SHARED_ROOT` points to the synchronized, private CrUsH-3d Drive folder.
The worker runs in the restored Colab runtime using the same folder, approved
preset and the measured frame rate of an approved test render.

- The pinned wardrobe set must include the approved reference stills for each host.
- Exact generated voice parts up to 12 seconds are staged with checksums, episode,
  scene, turn, speaker, direction and reference. Long parts are reported, not cut off.
- The existing private production render does not wait for the animation worker.
- The worker processes one pending job per invocation and saves a private review
  MP4, log and receipt. Source audio remains in V13; do not duplicate it.
- Returned footage must be reviewed for identity, outfit, eye line, lip sync and
  duration before editor placement. Automatic timeline insertion is not implemented.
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
