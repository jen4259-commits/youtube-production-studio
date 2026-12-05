# Storyboard fulfillment
Quick Draft saves a blueprint, captions draft and a per-scene JSON worklist, not a silent auto-render.
Fill storyboard reads an explicitly approved JSON manifest of exact scene visuals and exact
host voice parts. Files are linked without copying. Each voice part must match the script hash
in production_fulfillment.json. CapCut import adds those hashes for newly imported audio.
The manifest is {"approved":true,"visuals":[{"scene_id":"scene_1","type":"video","path":"file.mp4","rights_status":"owned","reviewed":true,"source_start":0}],"voices":[]}.
Voice records use scene_id, turn, part, speaker, path, script_sha256, approved_voice:true and rights_status.
Source-page direct media links are leads only, not licenses. Short urgent reports need a case-specific
producer reason; no exception to source, voice or visual checks. Apply the existing approved host
production sequence and review captions before final render. No automated TTS or rights clearance.
Audit without changing project files: python production_fulfillment.py /path/to/project
(the worklist itself is written). Pass --manifest /path/to/approved.json to link reviewed media.
Auto AI selection is now local Ollama; cloud providers require explicit selection.

Each audit also writes a distinct unapproved asset_manifest_*.json template. Fill only the reviewed
records; remove unused rows before approval. To retrieve an authorized direct public visual rather
than link a local file, leave path empty and supply download_url, download_authorized:true,
rights_status, reviewed:true and specific rights_notes. The app checks MIME type and caps each
download at 256 MiB. Reuses the exact URL's cached local file. Existing cloud-mounted files can
be linked with absolute paths; no new Drive account is assumed. Voice generation is not automatic:
use approved exact CapCut output or other already authorized voice files. The GUI now performs
fulfillment on a worker while preventing concurrent project edits.
