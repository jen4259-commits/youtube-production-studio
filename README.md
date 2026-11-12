# YouTube Production Studio

Desktop app for creating YouTube videos from footage, narration, images, and music, with a Google Sheets case tracker workflow for starting investigative episode projects.

## Features
- Create projects
- Load episode cases from the public Google Sheets case tracker
- Preview the selected case's tracker details in the app
- Start a case project in one click with a saved case record and verification-first episode brief
- Fill the script editor with a research-first template based on the selected case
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

1. Choose **Refresh tracker** to load the published sheet. The sheet must be shared for viewing and the computer must be online.
2. Select a case to preview its category, jurisdiction, footage and records leads, narration angle, and tracker status.
3. Choose **Start production project** to create a uniquely named folder under `projects/` with `case_tracker.json` and `episode_brief.md`.
4. Choose **Use case script template** to fill the script editor with a research-first outline. Existing script text must be confirmed before replacement.
5. Choose **Add case card to timeline** after starting the project to add a conspicuously labeled, eight-second research placeholder at the end of the timeline.
6. Review primary records and source footage, fact-check the script, and clear reuse rights before rendering or uploading.

The case card is a placeholder graphic, not source footage or evidence. The workflow does not download the tracker’s linked media, verify the spreadsheet's assertions, clear reuse rights, render a finished episode, or publish/upload anything. The sheet currently exposes link labels as text; use the original sheet to locate its actual linked materials.

## YouTube upload setup
Before uploading, create a Google Cloud project and enable the YouTube Data API v3. Download your OAuth client file and save it as `client_secret.json` in the project root.

## Notes
- Use CapCut TTS as the narration source.
- Background music is ducked when narration is active.
- Original video audio is muted while narration is playing.
