# CrUsH Obsidian Diamond — private USD preview runtime

This is a functioning vertical slice, not an implementation of every registered capability. It uses OpenUSD's actual references, sublayers and VariantSets, the existing leased SQLite queue, Blender's headless USD importer, FFmpeg and ffprobe. Presto, StageCraft and Sony's proprietary systems are architectural benchmarks, not installed products.

## Runtime

Use a separate Python 3.12 environment for CrUsH with `usd-core==26.11`; the verification environment also uses `pytest==9.2.0`. Blender, FFmpeg and ffprobe must be installed. No paid APIs are used. The current preview worker uses Cycles CPU at 320×180, not validated Metal GPU rendering.

From the repository root:

```bash
uv venv --python 3.12 .venv-usd
uv pip install --python .venv-usd/bin/python usd-core==26.11 pytest==9.2.0
.venv-usd/bin/python -m pytest -q tests/test_usd_shot_factory.py tests/test_crushd_operations_queue.py tests/test_script_appearance.py tests/test_studio_controls.py
```

For a synthetic smoke test use a fresh, nonexistent output directory:

```bash
PYTHONPATH="$PWD" .venv-usd/bin/python scripts/verify_usd_preview.py /absolute/new/validation-directory
```

For an approved scene, provide an explicit tagged script, approved voice ID mapping, and registry containing checksum-pinned self-contained USD character assets and explicit camera and lighting presets. The compiler produces plans only; it does not synthesize voices or infer appearance changes. Actual cast asset variants must already exist. The worker supports 1–12 shots.

```bash
.venv-usd/bin/python -m netflix_studio_engine.usd_shot_factory approved.fountain --episode EP01 --voices approved-voices.json --registry approved-assets.json --out /absolute/new/stages
.venv-usd/bin/python -m netflix_studio_engine.lights_out_preview --queue /absolute/queue.sqlite3 enqueue /absolute/new/stages/receipt.json /absolute/new/previews
.venv-usd/bin/python -m netflix_studio_engine.lights_out_preview --queue /absolute/queue.sqlite3 work-once
.venv-usd/bin/python -m netflix_studio_engine.lights_out_preview --queue /absolute/queue.sqlite3 dashboard /absolute/new/dashboard.html
```

The dashboard is a responsive private HTML snapshot, not a live camera feed. The 18 roles map to existing department IDs; no autonomous agents are implied to be active merely because their roles are shown. The preview is deliberately silent and still-image based; it is not a lip-synced episode, perceptual QC pass, broadcast master or legal clearance. No publication, payment, account change, continuous scheduler installation or automatic cloud GPU provisioning takes place.

Remaining integrations: actual approved cast rigs and variants, measured approved voice audio, phoneme/viseme and body motion curves, animated shot rendering, Metal/OCIO/OTIO conform, full-runtime QC, authorized cloud compute and live authenticated control deck. No substitutions or paid fallback.
