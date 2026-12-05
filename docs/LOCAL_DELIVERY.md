# Local scheduling and delivery
Run python radar_job.py for a single ranked scan and isolated case queue. Run python install_radar_schedule.py
once to opt into 7 AM and 6 PM macOS local-time scans. Requires the Mac to be available and Ollama running.
Existing launch agents are not overwritten. This is not continuous breaking-news coverage.

A managed final render must have an audio and video stream and match its timeline duration before a
render receipt is recorded. The receipt links the exact final file hash to the project timeline,
sources, assets and captions. The upload flow rejects a stale master. This is structural verification,
not automatic fact-checking or a guarantee of cinematic quality.

For tomorrow's confirmed documentary, select and review a 15–60 second excerpt. Create a private
schedule JSON: {"project_name":"exact project name","confirmed":true,"excerpt_reviewed":true,
"release_at":"2026-12-06T18:00:00-06:00","start":30,"end":60}. Run
python delivery_tools.py /path/to/project /path/to/schedule.json. This exports a 1080x1920 MP4
with original picture preserved and no invented premiere promise. No upload or release occurs.
The date must actually be tomorrow at execution time. Automated selection, captions for new CTA,
platform scheduling and actual live feeds remain pending.
