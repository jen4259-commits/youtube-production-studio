# YouTube Production Studio

Desktop app for creating YouTube videos from footage, narration, images, and music, with a Google Sheets case tracker workflow for starting investigative episode projects.

## Features
- Create projects
- Load episode cases from the public Google Sheets case tracker
- Start a case project in one click with a saved case record and verification-first episode brief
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
2. Select a case and review the spreadsheet's footage, records, narration, and production-status fields.
3. Choose **Start production project for selected case**. The app creates a uniquely named folder under `projects/` and saves `case_tracker.json` and `episode_brief.md` there.
4. Review the original records and source footage, add media to the project, write/review the narration, then use the editor's timeline, subtitle, render, and upload controls.

Starting a project is the one-click setup step; it does not invent a finished script, download footage, clear reuse rights, render a video, or publish/upload anything. Descriptions and status labels in the spreadsheet are leads only and should be checked against primary sources. The sheet currently exposes link labels as text; use the original sheet to locate its actual linked materials.

## YouTube upload setup
Before uploading, create a Google Cloud project and enable the YouTube Data API v3. Download your OAuth client file and save it as `client_secret.json` in the project root.

## Notes
- Use CapCut TTS as the narration source.
- Background music is ducked when narration is active.
- Original video audio is muted while narration is playing.
