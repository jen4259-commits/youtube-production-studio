# YouTube Production Studio

Desktop app for creating YouTube videos from footage, narration, images, and music.

## Features
- Create projects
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

## YouTube upload setup
Before uploading, create a Google Cloud project and enable the YouTube Data API v3. Download your OAuth client file and save it as `client_secret.json` in the project root.

## Notes
- Use CapCut TTS as the narration source.
- Background music is ducked when narration is active.
- Original video audio is muted while narration is playing.
