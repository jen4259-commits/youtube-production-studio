# MediaInfo Tier 3 certification

Upstream: https://github.com/MediaArea/MediaInfo.git (CLI/GUI for MediaInfoLib; BSD-2-Clause and additional license notices; dependency review pending).
2026-12-13 host audit: mediainfo not found on PATH; Homebrew returned no installed version; FFprobe present; Data volume 3.1 GiB free. Other environments unverified.

Gate: reuse existing installation if located, otherwise pin compatible CLI release after storage review. Generate original synthetic AV fixture; compare MediaInfo JSON with FFprobe for stream types, dimensions, frame rate, duration, audio sample rate and channels; validate missing/corrupt inputs, require nonzero duration and SHA-256 receipts, flag discrepancies for review. Do not infer rights, caption alignment, or perceptual quality from metadata. Run full regression before merge.

Status: SOURCE_VERIFIED; CLI_NOT_FOUND; INSTALL_HELD_FOR_STORAGE; FUNCTIONAL_TEST_PENDING; NOT_APPROVED_FOR_MERGE.
