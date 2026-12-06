"""Local OAuth only; never sends credentials to the production logs."""
from pathlib import Path
import os
import tempfile
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES=["https://www.googleapis.com/auth/youtube.upload","https://www.googleapis.com/auth/youtube.force-ssl"]

def get_delivery_service():
    root=Path.home()/"Library"/"Application Support"/"JiN-Xd Studio"
    root.mkdir(parents=True,exist_ok=True)
    destination=root/"youtube_delivery_token.json"
    original=root/"youtube_token.json"
    creds=None
    for token in (destination,original,Path.cwd()/"token.json"):
        if not token.is_file():
            continue
        try:
            candidate=Credentials.from_authorized_user_file(str(token))
            if not candidate.has_scopes(SCOPES):
                continue
            if candidate.expired and candidate.refresh_token:
                candidate.refresh(Request())
            if candidate.valid:
                creds=candidate
                break
        except Exception:
            continue
    if creds is None:
        configured=os.environ.get("JINXD_YOUTUBE_CLIENT_SECRETS")
        candidates=[Path(configured).expanduser()] if configured else [
            Path.cwd()/"youtube_client_secrets.json",Path.cwd()/"client_secret.json",
            Path.home()/"Desktop"/"JiN-Xd_Production_Library"/"04_Scripts_Assemblers_And_Workflows"/"youtube_client_secrets.json"]
        secret=next((p for p in candidates if p.is_file()),None)
        if secret is None:
            raise FileNotFoundError("Configure the existing YouTube OAuth client file.")
        try:
            creds=InstalledAppFlow.from_client_secrets_file(str(secret),SCOPES).run_local_server(port=0)
        except Exception as exc:
            raise RuntimeError("YouTube OAuth did not complete ("+type(exc).__name__+").") from None
    if not creds.valid or not creds.has_scopes(SCOPES):
        raise ValueError("YouTube did not grant the required delivery and caption permissions.")
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=root,delete=False) as stream:
        path=Path(stream.name)
        stream.write(creds.to_json())
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.chmod(path,0o600)
        path.replace(destination)
    finally:
        path.unlink(missing_ok=True)
    return build("youtube","v3",credentials=creds,cache_discovery=False)
