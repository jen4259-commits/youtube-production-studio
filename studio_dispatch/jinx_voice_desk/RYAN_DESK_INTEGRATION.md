# Ryan / JINX: Continuous founder conversation

This is a **private pre-deployment candidate**, not a running service. JINX is the existing ChatGPT collaborator; Dot remains the coordinator. This staged bridge is not the original chat. Its direct Responses route is unconfigured and is not approved for paid use. It intentionally does not guess how to attach an API request to a consumer ChatGPT conversation. This desk keeps its own private thread; the saved history in the ChatGPT app is not copied or linked.

## One session, many spoken turns

- The seated founder desk opens the private talk panel. Press **Start continuous talk** once. Thereafter short silences end a turn; listening resumes after playback. **Interrupt reply** stops playback, **Stop talk** releases the mic. Hiding the tab also stops the mic.
- Voice recognition uses the configured OpenAI transcription model. Raw mic audio is not logged or saved by the desk; publishing or retention on a provider is not controlled by this candidate. The transcript and responses are saved privately on the bridge host under the protected user directory.
- JINX uses the same stored thread for the next turn even after a restart; this candidate sends up to the most recent 42 completed exchanges to the model, and does not claim unlimited context.
- Ryan’s approved Orus reference is not established as JINX’s ChatGPT voice. Orus synthesis is off by default; any separate explicitly authorized Ryan proof must use intentional opt-in and the pinned reference. The existing authorized master WAV is verified by its SHA-256 before any audio. Captions only if the voice is unavailable or the audio does not validate; no fallback voice and no placeholder body.

## What the assistant can actually do here

- Read the seven-floor directory.
- Read back a verified previous private Production QA snapshot (the 13-second Diamond Impact preview; not release clearance).
- Prepare an unsent studio-job draft. Dispatch, live floor equipment, lighting/camera operation, publication, sending messages, paid actions and remote command execution are not connected in this candidate.
- A floor read or job proposal is not evidence that staff, services, or production jobs are live. Use independent worker receipts in the next integration increment.

## Private setup (secrets only through the existing approved secret store)

Use the studio’s existing authorized Cloud/Lightning host or a private loopback development session. The server binds only to **127.0.0.1**, with a protected founder access code and no CORS. Access from the desktop must be via an approved authenticated same-origin loopback port forward; do not expose the server directly to the Internet. Short network interruptions retry the same turn ID while the desk remains open; navigating away stops microphone access. Completed turns survive process restart only if the same private database persists. The provided desk shortcut opens 127.0.0.1:18367 only.

1. On the bridge host, configure **STUDIO_OPENAI_API_KEY**, **STUDIO_OPENAI_MODEL**, and **STUDIO_TRANSCRIPTION_MODEL** from an explicitly authorized connection. Do not enable billing or use metered keys under the studio’s zero-extra-cost decision. Do not paste keys into chat, source, Drive, or the Godot pack.
2. Leave Orus off for JINX. Only for a separately authorized Ryan voice proof set **STUDIO_RYAN_ORUS_PROOF_ENABLED=1** and configure **STUDIO_GEMINI_TTS_KEY**, **STUDIO_GEMINI_TTS_MODEL**, and **STUDIO_RYAN_MASTER_WAV** through approved studio settings. Use the existing verified master, not a cloned or substituted voice. Keep production execution and publication locked independently.
3. Optionally set **STUDIO_APPROVED_QA_RECEIPT** to the supplied private snapshot. It is historic readback, not a new job or worker connection.
4. Run `python3 ryan_bridge.py` after authorized setup. Retrieve the founder code securely from the host’s protected Ryan settings directory; it is never bundled. Use an approved native mic permission when the owner starts a talk session.
5. Verify live acceptance with the owner: start once, talk through at least three turns, return to an earlier reference, ask for a floor route and a job draft, confirm no launch, hear Orus, stop the mic, and reopen the same private desk. No new OAuth scope, Live listener exposure, or spend was authorized here.

Verified locally: context across restart and replay; API payload contract with a mock provider; six tests overall; authenticated loopback access and cross-origin rejection; synthetic QA receipt lookup; locked Orus request and captions-only on missing credentials. The reconnect test drops a request and checks its retry reuses the same ID. **Live OpenAI conversation, microphone on the owner's Mac, actual Orus playback, and job execution have not been verified.**
