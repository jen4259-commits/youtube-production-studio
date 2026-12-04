from pathlib import Path
from typing import Callable

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
UPLOAD_CHUNK_SIZE = 8 * 1024 * 1024


def get_authenticated_service():
    creds = None
    project_root = Path.cwd()
    token_path = project_root / "token.json"
    client_secret_path = project_root / "client_secret.json"

    if token_path.is_file():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None
        if not creds or not creds.valid:
            if not client_secret_path.is_file():
                raise FileNotFoundError(
                    "YouTube OAuth client_secret.json was not found in the project root."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secret_path), SCOPES)
            creds = flow.run_local_server(port=0)

        with open(token_path, "w", encoding="utf-8") as token:
            token.write(creds.to_json())

    return build("youtube", "v3", credentials=creds)


def upload_to_youtube(
    video_path: str,
    title: str,
    description: str,
    privacy_status: str = "private",
    progress_callback: Callable[[float], None] | None = None,
):
    video_file = Path(video_path)
    if not video_file.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")
    if privacy_status not in {"private", "unlisted", "public"}:
        raise ValueError("privacy_status must be private, unlisted, or public.")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string.")
    if len(title) > 100:
        raise ValueError("YouTube titles are limited to 100 characters.")

    youtube = get_authenticated_service()

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": ["youtube", "automation", "creator", "content"],
            "categoryId": "22",
        },
        "status": {
            "privacyStatus": privacy_status
        },
    }

    media = MediaFileUpload(
        str(video_file),
        chunksize=UPLOAD_CHUNK_SIZE,
        resumable=True,
        mimetype="video/mp4",
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        status, response = request.next_chunk(num_retries=3)
        if status is not None and progress_callback is not None:
            progress_callback(status.progress())
    return response
