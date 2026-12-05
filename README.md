# YouTube Production Studio

Desktop app for creating YouTube videos from footage, narration, images, and music, with a Google Sheets case tracker workflow for starting investigative episode projects.

## Features
- Create projects and load episode cases from the public Google Sheets tracker
- Preview tracker details, import a case into a project shell, and save a research brief with a source-conscious script draft
- Research and compile a selected tracker case in one action, including tracker URLs, an unverified timed outline, and its blueprint PDF
- Generate an editable episode blueprint with a source/rights ledger, timestamped scene plan, three-host cue slots, overlays, platform-review prompts, and local render/caption settings
- Review tracker claims and fact-check items; claims start unverified and require citations before being marked verified
- Add a clearly marked case research title card to the timeline
- Step-by-step case-to-export workflow with a concise rationale for each step
- Drag public source links into the source ledger without fetching or downloading them
- Drag local video, audio, and image files into the asset panel; each import still requires rights confirmation
- Create and reopen versioned case/episode projects
- Search Internet Archive metadata and save direct source links (no media is downloaded)
- Search public DocumentCloud records, MuckRock's public search page, and GDELT news coverage
- Collect results from all registries, check link availability without reading page/media bodies, and add links to the source ledger in one step
- Fetch and inspect selected public pages, PDFs, JSON/CSV data, and HTML tables with a local cache
- Run a one-prompt registry research and episode-draft workflow using retrieved source text
- Download direct public media files only after an explicit user rights confirmation
- Build a scene-ordered edit timeline with labeled footage-needed placeholders
- Export CapCut TTS scripts in numbered chunks under 500 characters each
- Measure and align matching per-scene CapCut audio exports to the edit timeline
- Render a low-resolution review preview
- Track case research, citations, verification status, asset provenance, rights, and attribution
- Draft sourced story scenes with OpenAI, Gemini, or a local Ollama model
- Plan narration, evidence-playback pauses, scene timing, and a target runtime
- Export `<episode name>.blueprint.pdf` with sources, rights inventory, timing, narration, and production prompts
- Add authorized video, image, and audio assets; record or import narration
- Generate scene-timed SRT subtitles, preview media, render MP4 output, and optionally upload to YouTube
- Upload selected MP4s in resumable background chunks with progress and completion feedback
- Archive rendered episodes, blueprints, captions, source links, project records, and available assets to the configured Google Drive folder
- Verify every uploaded file by size and checksum before automatically removing app-managed working copies
- Apply a consistent JiN:X'd brand mark to rendered episodes
- Retain local working copies whenever Drive authentication, upload, or verification fails

## Setup

1. Install Homebrew and Python on macOS:
   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   brew install python ffmpeg
   ```

2. Clone the repo and install requirements:
   ```bash
   cd youtube-production-studio
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

   For development and tests, install the dev requirements (they include the app requirements):
   ```bash
   pip install -r requirements-dev.txt
   python -m unittest discover -s tests -p 'test_v2.py' -v
   ```

3. Run the app:
   ```bash
   python app.py
   ```

## Case research and AI

Internet Archive search uses its public metadata endpoint; DocumentCloud and GDELT provide public search APIs that do not require API keys; and MuckRock search uses its public website search page when API credentials are absent. MuckRock's separate request API requires authentication. Use **Collect + check links + add sources automatically** to search all registries, test result links with body-free HTTP HEAD requests, and add the records to the ledger. The check reports link availability only; it does not fetch page or media content, validate claims, or determine rights. Restricted responses, unsupported redirects, and network failures are marked for manual checking. Search results are leads, not proof of a claim or permission to reuse material. Add court, agency, YouTube, news, and other direct URLs manually to the source ledger and mark claims fact-checked only after reviewing the source.

The MuckRock request API endpoint is `https://www.muckrock.com/api_v2/`; the app uses the public `https://www.muckrock.com/search/` page for no-key searching. DocumentCloud search uses `https://api.www.documentcloud.org/api/`, GDELT news search uses `https://api.gdeltproject.org/api/v2/doc/doc`, and Internet Archive uses `https://archive.org/advancedsearch.php`. GDELT's DOC search covers roughly the most recent three months, so use primary records for case facts and older-case research. Older MuckRock API examples such as `/api/v1/` may no longer be valid. MuckRock API credentials are optional and are only needed for authenticated API requests; configure either a short-lived access token or local credentials to use those:

```bash
export MUCKROCK_ACCESS_TOKEN="your-access-token"
# Or let the app request an access token when searching:
export MUCKROCK_USERNAME="your-muckrock-username"
export MUCKROCK_PASSWORD="your-muckrock-password"
```

Keep credentials local and private. The app does not file public-records requests. Source services may rate-limit searches. The generic source fetcher runs on a worker thread in the UI, caches extracted text/tables in the project folder, and accepts only public HTTP(S) hosts on standard ports. It limits response size and redirects, rejects private-network destinations, and reports blocked, rate-limited, malformed, and timed-out responses. HTML text/tables, JSON, CSV, and PDFs are supported; no access restrictions are bypassed. MuckRock's public website search is used only for search results, not broad search-engine scraping; use supported registry searches and add other source URLs directly.

For real generative AI without a provider API key, install [Ollama](https://ollama.com/download), then download a model once:

```bash
ollama pull qwen3:4b
```

Keep Ollama running and select **Ollama local model (No API Key)** in the AI panel. The app connects only to Ollama on this computer at `127.0.0.1:11434`; episode drafting and source summaries are processed locally. The 4B model uses about 2.5 GB on disk and requires more memory; generation may be slow on this 8 GB Mac. If it struggles, set `OLLAMA_MODEL=qwen3:0.6b` to use the smaller model instead. Generation uses your computer's memory and processing power.

Alternatively, choose **OpenAI / ChatGPT API** or **Google Gemini API**; API access is separate from a consumer ChatGPT or Gemini subscription. Use **Set API key securely** to store the provider key in the macOS Keychain, or configure it in your local environment before launching:

```bash
# For OpenAI:
export OPENAI_API_KEY="your-api-key"
# Optional OpenAI model:
export OPENAI_MODEL="gpt-4.1-mini"

# Or, for Gemini:
export GEMINI_API_KEY="your-api-key"
# Optional Gemini model:
export GEMINI_MODEL="gemini-2.5-flash"

# Optional default selection in the app:
export AI_PROVIDER="ollama"  # or "openai", "gemini", or "auto"
export OLLAMA_MODEL="qwen3:4b"
python app.py
```

**Auto** uses OpenAI or Gemini when configured; if neither key is available it falls back to built-in templates, which are not a generative AI model. Do not put API keys in the repository or project files. Missing credentials, unavailable local models, and API errors are reported in the app. Direct URLs for YouTube, news, courts, agencies, and any other sources can be added manually even when the source does not provide an integrated search API.

Type the case and request directly into the AI prompt, for example: “Research the case of [name], establish the timeline and sentencing, and build a sourced 30-minute episode with narration and evidence pauses.” Press Enter or click **Run episode workflow**; no separate case or search field is required. If no project is open, the app creates one automatically. The prompt itself is used as the search query unless the optional source-search field is filled. The app searches supported public sources, fetches readable public source text, sends it to the selected AI provider, adds discovered source links and drafted scenes, and exports a blueprint PDF. It builds a scene-ordered timeline from existing rights-cleared project media; scenes without suitable local media receive a clearly labeled placeholder card. It then renders a 960x540 review preview in the background. Existing scenes are replaced only after a confirmation prompt.

The workflow does not infer media rights or download footage automatically from search results. To download a direct public media-file URL, use **Download direct media URL (confirm rights)**, select a rights basis, and confirm that it is accurate. The downloader accepts only public HTTP(S) hosts and recognized media types, enforces a 2 GiB size limit, and does not fetch YouTube watch pages or bypass logins. A rights declaration is the user's confirmation, not an automated legal determination.

CapCut does not provide a public narration API for its voice. Use **Export CapCut scripts (500 characters each)** to create numbered text files and a manifest. Generate one CapCut TTS clip per text file, preserving the filename (for example `scene_001_turn_02_anon_part_01.wav`). Use **Import CapCut scene clips** and select all matching audio files. The app measures each clip, places it at the matching speaker-turn start, and extends a scene if its narration takes longer than the planned duration. This aligns scene-level audio/video timing; it does not automatically transcribe or word-align narration to raw evidence. Generated captions can be edited and must be checked against the audio before final rendering. Search results and AI scenes are leads/drafts; review sources, claims, legal distinctions, citations, rights, and timing. API failures, unavailable search results, and unreadable source pages are reported rather than replaced with invented research. Final rendering remains separate from YouTube publishing.

## Media rights, timing, and cleanup

The app requires a rights basis before copying a local media file into a project. Supported declarations are ownership, a license, verified public domain, or other authorization. Public-record availability alone does not establish reuse rights. Keep source URLs and required attribution with each asset.

The scene editor stores narration text, source links, durations, and evidence/pause cues. Subtitle timings follow those scene durations; they are scene-level estimates, not word-level speech recognition. Exact synchronization still requires the narration and evidence audio to be placed and reviewed on the timeline. Original video audio plays at normal level outside narration and is reduced under narration.

Every final render starts a Google Drive archive to the **Google Drive Master Suite** folder in `data/JiNXd_V2_MASTER_100_EPISODES_HUB.md`. Configure an OAuth client as `client_secret.json` in the app folder; the app stores its separate Drive refresh token in the operating system's credential vault. On first use, Google sign-in grants Drive access. The archive includes the final MP4, blueprint PDF, reviewed SRT when present, project record, source-link ledger, and every available project asset. Its manifest records file sizes and checksums. Publicly shared Drive folders/files and missing or sensitive-looking project assets block cleanup. Only after all uploads, privacy checks, and checksum checks succeed does the app delete registered app-managed copies inside the project's `assets/` folder. It retains the final render, blueprint, project data, source records, and original files outside that folder. If sign-in, upload, or verification fails, cleanup is skipped and the error is shown.

The Drive archive is private storage, not publication approval. Public YouTube release remains a separate, manually initiated action; archive success does not imply that media rights, claims, redactions, captions, or publication safety have been independently validated.

## Case tracker workflow

1. Choose **Refresh tracker** to load the public sheet and select a case.
2. Choose **Research & compile draft blueprint** to create a unique project, search public registries, fetch readable pages from tracker-supplied links, add those links and search results to the source ledger, and export a draft blueprint with a 30-minute target and the research prompt. Claims and rights remain unverified; this action does not download media, render, or publish. The built-in no-key fallback creates a timed placeholder outline rather than a fact-checked script.
3. Or choose **Import case into project shell** for a manual workflow. This creates a unique folder under `projects/`, saves case metadata and a research brief, and pre-fills the script editor with a curated, source-conscious intro, episode outline, and outro.
4. Work through the fact-check checklist. It is saved in `research_status.json` within the active case project.
5. Review the tracker-claim table. Every non-empty tracker field starts **UNVERIFIED**. Enter a primary-source citation or reference in the third column; only then can you mark that item **VERIFIED**. Verification badges record the producer's review and are not an independent fact-check.
6. Review primary records and source footage, add media to the project, complete the script's source log, and clear reuse rights before rendering or uploading.
7. Choose **Edit/export episode blueprint** for the imported case to revise `episode_blueprint.md` in the project or export a Markdown copy. Tracker URLs remain research references; document permission and provenance for each source before using footage.
8. Generate draft blueprints from the separate 100-episode master tracker with `python3 scripts/generate_episode_blueprints.py --dry-run`, then omit `--dry-run` to create missing `data/episodes/EP-##/episode_blueprint.md` files. Existing blueprint files are never overwritten.

The curated intro/outro is a draft with explicit source placeholders, not a fully fact-checked narration. The case-card feature adds a conspicuously labeled placeholder graphic, not source footage or evidence. The workflow does not download the tracker’s linked media, verify the spreadsheet's assertions, clear reuse rights, render a finished episode, or publish/upload anything.
The blueprint is a planning worksheet, not automated research, platform compliance advice, rights clearance, or a finished edit. Cleanup defaults to generated intermediates only; original media, case records, and research files are not deleted by this workflow.

## Google OAuth setup
Create a Google Cloud project, enable the Google Drive API and YouTube Data API v3, configure an OAuth desktop client, and save the client file as `client_secret.json` in the app folder. The first Drive archive and YouTube upload each request the required Google sign-in scopes and keep separate local tokens. Never commit OAuth client files or tokens.

## Episode assembler v10

The macOS launcher accepts the same episode paths as the desktop project workflow:

```bash
./scripts/run_assemble_all_v10.command \
  --ep EP-01 \
  --dry-run \
  --dir "$HOME/Desktop/JiNXd_V2_100_Episodes_SAFE" \
  --host-media "$HOME/Desktop/JiNXd_100_Episodes_Master/HOST_MEDIA" \
  --master-media "$HOME/Desktop/JiNXd_100_Episodes_Master"
```

Remove `--dry-run` only after narration, host media, caption cards, source citations, rights, and the production timeline are complete.

## Episode source drafts

Draft blueprints and SRT files are stored under `data/episodes/<EP-ID>/`.
EP-02 assets are in `data/episodes/EP-02/`; the footage download command is
local and should be run only after confirming reuse rights.

The master hub is in `data/JiNXd_V2_MASTER_100_EPISODES_HUB.md`. The portable
startup launcher is `scripts/jinxd_start_here.command`; it defaults to a
safe EP-26 dry run and accepts an episode ID as its first argument.

## Notes
- Use CapCut TTS as the narration source.
- Background music is ducked when narration is active.
- Original video audio is reduced while narration is playing.
