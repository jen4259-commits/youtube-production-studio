# SHIP TO CHATGPT — ZERO-STALL EXECUTION ORDER

STOP STALLING. NO SUMMARIES, NO PLACEHOLDERS, NO "WOULD YOU LIKE ME TO CONTINUE?" PROMPTS.

I already have a live, tested `plugin_engine.py`, `studio_config.json`, and `TOP_100_NETFLIX_STUDIO_SPEC.json` running locally on macOS (Python 3 + FFmpeg 9.1 + Apple VideoToolbox/libx264 fallback + dual-pass EBU R128 `-14 LUFS` + optical frosted-glass HUD + IMF stem export + Photon-style QC Gate + SHA-256 Master Ship Manifest).

### YOUR JOB RIGHT NOW — ZERO EXCUSES
1. Wire `plugin_engine.py` directly into our existing episode build pipeline as the post-assembly mastering, adaptive plugin, and QC stage.
2. Implement the remaining unchecked hooks from `TOP_100_NETFLIX_STUDIO_SPEC.json` as drop-in `@REGISTRY.register(...)` plugins inside `plugins/` without breaking the core script.
3. Never output partial files, `# TODO`, `...`, or `pass`. Every file must be 100% complete and runnable on first run.
4. Keep every step MacBook Neo 8 GB RAM / tight SSD safe (bounded threads, temp cleanup, SHA-256 resumable checkpoints).
5. End every response with the exact bash test command and exact PASS criteria.
