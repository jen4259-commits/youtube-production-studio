# YouTube Production Studio

Desktop app for creating YouTube videos from footage, narration, images, and music, with a Google Sheets case tracker workflow for starting investigative episode projects.

## Features
- Create projects
- Load episode cases from the public Google Sheets case tracker
- Preview the selected case's tracker details in the app
- Import a case into a project shell in one click, with case metadata, a research brief, and a curated intro/body/outro script draft
- Generate an editable episode blueprint with a source/rights ledger, timestamped scene plan, three-host cue slots, overlays, platform-review prompts, and local render/caption settings
- Use an editable fact-check checklist saved with the active project
- Review each tracker field's verification badge; claims start **UNVERIFIED** and require a source citation before they can be marked **VERIFIED**
- Add a clearly marked case research title card to the end of the project timeline
- Add video, image, and audio assets
- Record or import narration
- Sequence media on a timeline
- Generate SRT subtitles
- Render final MP4 output
- Upload to YouTube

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

3. Run the app:
   ```bash
   python app.py
   ```

## Case tracker workflow

1. Choose **Refresh tracker** to load the public sheet and select a case.
2. Choose **Import case into project shell**. This creates a unique folder under `projects/`, saves case metadata and a research brief, and pre-fills the script editor with a curated, source-conscious intro, episode outline, and outro.
3. Work through the fact-check checklist. It is saved in `research_status.json` within the active case project.
4. Review the tracker-claim table. Every non-empty tracker field starts **UNVERIFIED**. Enter a primary-source citation or reference in the third column; only then can you mark that item **VERIFIED**. Verification badges record the producer's review and are not an independent fact-check.
5. Review primary records and source footage, add media to the project, complete the script's source log, and clear reuse rights before rendering or uploading.
6. Choose **Edit/export episode blueprint** for the imported case to revise `episode_blueprint.md` in the project or export a Markdown copy. Tracker URLs remain research references; document permission and provenance for each source before using footage.
7. Generate draft blueprints from the separate 100-episode master tracker with `python3 scripts/generate_episode_blueprints.py --dry-run`, then omit `--dry-run` to create missing `data/episodes/EP-##/episode_blueprint.md` files. Existing blueprint files are never overwritten.

The curated intro/outro is a draft with explicit source placeholders, not a fully fact-checked narration. The case-card feature adds a conspicuously labeled placeholder graphic, not source footage or evidence. The workflow does not download the tracker’s linked media, verify the spreadsheet's assertions, clear reuse rights, render a finished episode, or publish/upload anything.
The blueprint is a planning worksheet, not automated research, platform compliance advice, rights clearance, or a finished edit. Cleanup defaults to generated intermediates only; original media, case records, and research files are not deleted by this workflow.

## YouTube upload setup
Before uploading, create a Google Cloud project and enable the YouTube Data API v3. Download your OAuth client file and save it as `client_secret.json` in the project root.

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
- Original video audio is muted while narration is playing.
