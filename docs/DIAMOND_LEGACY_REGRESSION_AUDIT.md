# Diamond legacy regression audit — 2026-12-06

Status: static integration audit; not a completed live acceptance test. Preserve all existing media, prior cuts, user-approved hosts and published episodes. No spending, publication, deletion, model installation or blind legacy execution.

## Recovered sources
- V13.2 unified agent: https://drive.google.com/file/d/1BMyI5VOSMxLtx2Dc-PQ8UJPcW0TYGVV6/view (1624 lines)
- V13 assembler: https://drive.google.com/file/d/1B4W3jWphHOkWtcd0XDKOZLT9Ak-5hVkg/view (1088 lines)
- V13 hardened agent: https://drive.google.com/file/d/1pCEYoeu2okJ15LIq8CtC4zuh4gNiUZnZ/view (4315 lines)
- Earlier hardened snapshot: https://drive.google.com/file/d/1d4gqzzrFCxYTom4ubkdPU38mllRZiNon/view (3852 lines)
- EP01 V13.6 surgical rebuild: https://drive.google.com/file/d/1U8-TXdqFCbWgVL8JELHal7KktnY4eoUw/view (922 lines)
- Runtime: https://drive.google.com/file/d/1HYlhkU6-icZ8itEkagnzcrxKE9PhEmMT/view
- Evidence builder: https://drive.google.com/file/d/1gyc4SdEBGU9NhIrJEOLE9M56NuTm39Bc/view
- Autopilot: https://drive.google.com/file/d/117imcMgK2Btc-uoQQ1ekP04nsAqhMipe/view
- Narration: https://drive.google.com/file/d/1PP8ZyYIQayV1xay5KIJ9ynWW-OBhEvXW/view
- Editorial standard: https://docs.google.com/document/d/1Y1xn0WXFJr8SV0WRLk7StiEU5W3FS2Q9/edit
- Fast Build introduction: f484938ab7d9009a8efe443e39ba55e6ab0c7f55 (ten-minute target; not proof of successful half-hour output).
- Five original Swift source files retrieved from user's Library; current local Diamond Swift source remains unverified.

## Confirmed regressions / recovery order
1. Replace narration-led lexical matching with source-first chronological candidate planning, using existing cut lists where available. Inspect source context and identity; retain independent audio. v133_plan_cuts, v133_evidence_quotes, v133_draft_narration are architectural references, not permission to execute old code. EP01's old hand-selected long clips demonstrate the earlier structure, but timestamps must be validated against exact source bytes. No arbitrary runtime padding or treating untranscribed CCTV as irrelevant.
2. Plan source audio, brief host bridges, and separate research/production metadata. Do not require 30 minutes of spoken script for a 30-minute episode. Detect repetition; reject rather than synthesize flawed dialogue.
3. Recover broadcast mix approach (duck only where appropriate, normalization, peak limiting, smooth handoffs). Original opening music stem unresolved; preserve source mix until appropriate stem found. Approved signature: Karma seated, Anon seated, Justice standing, rotating roundtable, fade immediately after Justice's final line, original warning, then case introduction. Do not restore old warning-first sequence. Local candidate boundaries: roundtable 7.25s; V5 warning 16.30s, subject to exact files and audiovisual review.
4. Restore source-context HUDs, timeline anchors, evidence pointers, legal spotlight cards, and full audio-derived captions. No invented timestamps, legal credentials, factual statements, footage identities or copyrighted reuse clearance. Use fictional editorial roles transparently. Honor victim dignity, separated recognition visuals, and labeled missing-evidence reconstructions.
5. Use fingerprinted checkpoints and measurable stage outputs; preserve older cuts and exact host voice caches. Stop zero-evidence repeat renders. Support clean thumbnail, podcast, shorts, QA sheet after viable master; no automated public distribution.
6. Native launcher parity: original PipelineRunner uses a bundled Python script via caffeinate/env python3, inherits environment and treats exit code zero as completed. Original PreflightManager hardcodes qwen3:4b, synchronous Ollama list and 3GB threshold; EpisodeModels hardcodes tracker/host roles and EP03 title override; ContentView limits controls to EP01–100 and exposes promotion; StudioApp is simple entry point. Compare exact current Diamond Swift sources before modification; route to pinned backend, explicit interpreter, shared preflight (15GB reserve), structured stage receipts, private-review states, dynamic tracker catalog, safe process control, no promotion shortcut. Preserve native playback and design.
7. Keep publication, spend, deletion, legacy API fallbacks and stock voice substitution disabled; do not blindly restore old autopilot. Original V13.5 runner can pad with B-roll and use external services. Original V13.6 rebuild has case-specific assumptions and scratch cleanup. Do not run it directly.

## Acceptance requirements
- EP01 audit measured 89.17 min raw, 2.62 min unique use, zero original-audio playback; latest failed planner yielded identical 270.291667s render. These are runtime observations, not editorial proof that all source footage is usable.
- Before rendering: report source IDs/hashes, validated offsets and nonoverlap, original-audio duration, planned host duration, source coverage, unresolved visual and factual gaps, and expected total runtime. Use substantive evidence; no false 30-minute target satisfaction.
- Verify exact source media visually and aurally; explicitly review silent CCTV; align and verify captions; check speaker identity, approved opening and music continuity. Render only a new viable plan. Full decode and technical checks do not establish editorial clearance.
- Verify app launches the exact backend commit and produces same private report and timeline as CLI; never call a short or flagged render final.
- Current audit is selective static analysis of the recovered major sources and complete read of five original Swift files, not an exhaustive line-by-line review of every archived episode script or a Mac execution test. Current Diamond source must be obtained from local launcher source directory for exact comparison. No functional code changed by this audit document.
