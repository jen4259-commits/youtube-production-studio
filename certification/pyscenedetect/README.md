# PySceneDetect certification

Upstream: https://github.com/Breakthrough/PySceneDetect.git
License: BSD-3-Clause (upstream repository; dependency licenses pending).

2026-12-13 Mac audit: CLI not found on PATH; tested Python import scenedetect failed; FFmpeg found at /opt/homebrew/bin/ffmpeg; 5.3 GiB free. Other environments not inspected.

Gate: locate shared studio environment before installing a pinned release; verify dependencies and storage budget. Generate a synthetic two-shot fixture using FFmpeg, detect expected cut within one frame, validate ordered contiguous frame ranges and SHA-256 input integrity, test adaptive detector on moving-camera fixture, reject corrupt input, run full regression. Store timestamps and receipts separately from immutable evidence. No automatic editorial cuts or publication. Human context review required.

Status: SOURCE_VERIFIED; HOST_DEPENDENCY_PARTIAL; INSTALL_AND_EXECUTION_PENDING; NOT_APPROVED_FOR_MERGE.
