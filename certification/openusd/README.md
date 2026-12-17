# OpenUSD — Tier 3 integration certification

Upstream: https://github.com/PixarAnimationStudios/OpenUSD.git
Official upstream default branch: dev
Purpose: interoperable USD scene assets for Blender, Godot, Unreal, and future cloud render workers.
Scope: verification only. Do not clone/build the full OpenUSD repository on the 8 GiB local machine without a reviewed storage and resource budget.

## Initial host inventory (2026-12-13)

- macOS ARM64, 8 GiB RAM; about 5.2 GiB free on Data volume during inspection.
- Blender 5.3.1 started successfully in background mode; `bpy.ops.wm.usd_import` and `bpy.ops.wm.usd_export` are present.
- System commands available: `/usr/bin/usdcat`, `/usr/bin/usdchecker`, `/usr/bin/usdzip`.
- `python3 -c 'import pxr'` failed (ModuleNotFoundError) in the tested Homebrew Python environment.
- Standalone OpenUSD installation and end-to-end roundtrip: NOT VERIFIED.

## Certification gates

1. Record exact upstream tag/commit, license, machine versions and integrity hashes of all test assets.
2. Use a tiny original USD scene, isolated temporary workspace, bounded memory and disk limits.
3. Export the scene from Blender; verify the generated file exists, has meaningful nonzero bytes, and parse it with `usdchecker` / `usdcat`.
4. Re-import into a fresh Blender scene and verify mesh objects, transforms, and camera properties within tolerance.
5. Hash input/output receipts with SHA-256; verify no unapproved modifications to host voices, evidence, or wardrobe.
6. Test interchange on Godot and/or Unreal/cloud workers separately; do not assume USD parity from Blender-only results.
7. Confirm full regression suite and render-media validators before merging. No publication approval granted by this gate.

## Status

SOURCE_VERIFIED; HOST_CAPABILITY_PARTIAL; END_TO_END_NOT_TESTED; INSTALL_HELD_FOR_STORAGE; NOT_APPROVED_FOR_MERGE.
