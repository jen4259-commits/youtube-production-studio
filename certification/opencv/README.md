# OpenCV Tier 3 certification

Upstream: https://github.com/opencv/opencv.git
Upstream license: Apache-2.0; review third-party codecs/models separately.
2026-12-13 host audit: tested Python import cv2 failed; Homebrew list returned no OpenCV version; Data volume 3.1 GiB free. Other environments unverified. Installation held for storage and shared environment review.

Gates: pin compatible release and dependencies shared with PySceneDetect; execute synthetic image conversion, frame decode, known motion and redaction fixtures; validate output streams, frame counts, timing, checksums and redaction coverage; preserve original media byte-for-byte; require manual review of redactions and enhancement labels. No identity or guilt inference. Test corrupt inputs and full regression before merge.

Status: SOURCE_VERIFIED; HOST_IMPORT_FAILED; INSTALL_HELD; FUNCTIONAL_TEST_PENDING; NOT_APPROVED_FOR_MERGE.
