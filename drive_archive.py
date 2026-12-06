from __future__ import annotations

import csv
import hashlib
import io
import json
import mimetypes
from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any

import keyring
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from blueprint import export_blueprint
from credentials import SERVICE_NAME
from project_manager import Project
from subtitles import validate_srt


DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"
DRIVE_TOKEN_KEY = "google_drive_oauth"
MASTER_DRIVE_FOLDER_ID = "1DwkkSe4uH2j3C5cNWsMdth_ary4ijJck"
UPLOAD_CHUNK_SIZE = 8 * 1024 * 1024


class DriveArchiveError(RuntimeError):
    pass


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _md5(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_name(value: str) -> str:
    cleaned = re.sub(r"[^\w .()-]+", "_", str(value), flags=re.UNICODE).strip(" .")
    return cleaned or "episode"


def _looks_sensitive(path: Path) -> bool:
    name = path.name.casefold()
    return (
        name.startswith((".env", "client_secret", "credentials", "token"))
        or path.suffix.casefold() in {".key", ".pem", ".p12"}
    )


def _drive_service(project_root: Path):
    credentials_root = Path.cwd()
    if not (credentials_root / "client_secret.json").is_file():
        credentials_root = project_root
    client_secret_path = credentials_root / "client_secret.json"
    credentials = None
    try:
        token = keyring.get_password(SERVICE_NAME, DRIVE_TOKEN_KEY)
        if token:
            credentials = Credentials.from_authorized_user_info(
                json.loads(token), [DRIVE_SCOPE]
            )
        if credentials and credentials.expired and credentials.refresh_token:
            try:
                credentials.refresh(Request())
            except Exception:
                credentials = None
        if not credentials or not credentials.valid:
            if not client_secret_path.is_file():
                raise DriveArchiveError(
                    "Google Drive OAuth is not configured. Place the OAuth client file "
                    "at client_secret.json in the app folder, then archive again."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(client_secret_path), [DRIVE_SCOPE]
            )
            credentials = flow.run_local_server(port=0)
        keyring.set_password(
            SERVICE_NAME,
            DRIVE_TOKEN_KEY,
            credentials.to_json(),
        )
    except DriveArchiveError:
        raise
    except Exception as exc:
        raise DriveArchiveError(
            f"Google Drive authentication failed ({type(exc).__name__})."
        ) from exc

    return build("drive", "v3", credentials=credentials, cache_discovery=False)


def _drive_find(service, name: str, parent_id: str, mime_type: str | None = None):
    escaped_name = name.replace("\\", "\\\\").replace("'", "\\'")
    query = (
        f"name = '{escaped_name}' and '{parent_id}' in parents and trashed = false"
    )
    if mime_type:
        query += f" and mimeType = '{mime_type}'"
    response = service.files().list(
        q=query,
        fields="files(id,name,mimeType,size,md5Checksum)",
        pageSize=100,
        supportsAllDrives=True,
        includeItemsFromAllDrives=True,
    ).execute()
    return response.get("files", [])


def _drive_folder(service, name: str, parent_id: str) -> str:
    folders = _drive_find(
        service, name, parent_id, mime_type="application/vnd.google-apps.folder"
    )
    if folders:
        return folders[0]["id"]
    result = service.files().create(
        body={
            "name": name,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [parent_id],
        },
        fields="id,name",
        supportsAllDrives=True,
    ).execute()
    if not result.get("id"):
        raise DriveArchiveError(f"Drive did not create the archive folder {name!r}.")
    return result["id"]


def _require_private_folder(service, folder_id: str):
    metadata = service.files().get(
        fileId=folder_id,
        fields="id,name,permissions(type,role)",
        supportsAllDrives=True,
    ).execute()
    if any(
        permission.get("type") == "anyone"
        for permission in metadata.get("permissions", [])
    ):
        raise DriveArchiveError(
            "The Drive archive destination is shared with anyone. Remove public link "
            "access before archiving; no working assets were deleted."
        )


def _local_archive_files(project: Project, rendered_video: Path) -> list[tuple[str, Path]]:
    if not rendered_video.is_file():
        raise FileNotFoundError(f"Rendered episode not found: {rendered_video}")

    blueprint_path = Path(export_blueprint(project))
    project.save()
    files: list[tuple[str, Path]] = [
        (rendered_video.name, rendered_video),
        (blueprint_path.name, blueprint_path),
        ("project.json", project.root / "project.json"),
    ]

    captions_path = project.root / "captions.srt"
    if captions_path.is_file():
        validate_srt(captions_path.read_text(encoding="utf-8"))
        files.append(("captions.srt", captions_path))

    # Managed newsroom final masters carry a render receipt. Export their
    # podcast from the exact reviewed picture lock before archiving delivery.
    # Older/manual archives without a receipt retain their existing behavior.
    if project.case_info.get("managed_newsroom") and (project.root / "output" / "render_receipt.json").is_file():
        from podcast_export import export_podcast
        package = export_podcast(project, rendered_video)
        files.extend([
            (f"podcast_{package.name}_episode.mp3", package / "episode.mp3"),
            (f"podcast_{package.name}_receipt.json", package / "receipt.json"),
        ])

    # Archive private short derivatives with their exact receipts and captions.
    # Archive success is not approval to post them.
    for package in sorted((project.root/"output"/"short_candidates"/"exports").glob("*")):
        if not package.is_dir() or package.name.startswith("."):
            continue
        if not re.fullmatch(r"[0-9a-f]{64}",package.name) or package.is_symlink():
            raise DriveArchiveError("Unrecognized short package; retain local files.")
        paths={name:package/name for name in ("clip.mp4","clip.srt","receipt.json","candidate.json")}
        if any(not p.is_file() or p.is_symlink() for p in paths.values()):
            raise DriveArchiveError("Incomplete short package: "+package.name)
        receipt=json.loads(paths["receipt.json"].read_text(encoding="utf-8"))
        candidate=json.loads(paths["candidate.json"].read_text(encoding="utf-8"))
        identity=hashlib.sha256(json.dumps(candidate,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        if identity!=package.name or receipt.get("candidate_sha256")!=identity or receipt.get("video_sha256")!=_sha256(paths["clip.mp4"]):
            raise DriveArchiveError("Short package checksum mismatch.")
        srt=paths["clip.srt"].read_text(encoding="utf-8")
        validate_srt(srt)
        if srt!=candidate.get("captions_srt") or receipt.get("source_sha256")!=candidate.get("source_sha256"):
            raise DriveArchiveError("Short candidate or captions do not match.")
        files.extend(("short_"+identity+"_"+name,p) for name,p in paths.items())

    source_buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        source_buffer,
        fieldnames=("title", "url", "publisher", "source_type", "verified", "notes"),
    )
    writer.writeheader()
    writer.writerows({
        key: source.get(key, "")
        for key in writer.fieldnames
    } for source in project.sources)
    sources_path = project.root / "output" / "drive_archive" / "source_links.csv"
    sources_path.parent.mkdir(parents=True, exist_ok=True)
    sources_path.write_text(source_buffer.getvalue(), encoding="utf-8")
    files.append(("source_links.csv", sources_path))

    for asset in project.assets:
        asset_path = Path(asset.get("path", "")).expanduser()
        if asset.get("local_copy_deleted"):
            continue
        if not asset_path.is_file():
            raise DriveArchiveError(
                f"Project asset {asset.get('id', asset_path.name)!r} is missing: "
                f"{asset_path}. No cleanup was performed."
            )
        if _looks_sensitive(asset_path):
            raise DriveArchiveError(
                f"Sensitive-looking asset {asset_path.name!r} cannot be copied to Drive. "
                "Remove it from episode assets and archive again; no cleanup was performed."
            )
        asset_name = f"{asset.get('id', 'asset')}_{asset_path.name}"
        files.append((f"assets/{_safe_name(asset_name)}", asset_path))

    return files


def _upload_file(service, local_path: Path, remote_name: str, parent_id: str) -> dict:
    matches = _drive_find(service, remote_name, parent_id)
    media_type = mimetypes.guess_type(local_path.name)[0] or "application/octet-stream"
    media = MediaFileUpload(
        str(local_path),
        mimetype=media_type,
        chunksize=UPLOAD_CHUNK_SIZE,
        resumable=True,
    )
    body = {"name": remote_name}
    if matches:
        request = service.files().update(
            fileId=matches[0]["id"],
            body=body,
            media_body=media,
            fields="id,name,size,md5Checksum",
            supportsAllDrives=True,
        )
    else:
        body["parents"] = [parent_id]
        request = service.files().create(
            body=body,
            media_body=media,
            fields="id,name,size,md5Checksum",
            supportsAllDrives=True,
        )

    response = None
    while response is None:
        _, response = request.next_chunk(num_retries=3)
    return response


def _verify_upload(service, remote: dict, local_path: Path):
    remote_id = remote.get("id")
    if not remote_id:
        raise DriveArchiveError(f"Drive returned no ID for {local_path.name}.")
    metadata = service.files().get(
        fileId=remote_id,
        fields="id,name,size,md5Checksum,permissions(type,role)",
        supportsAllDrives=True,
    ).execute()
    if any(
        permission.get("type") == "anyone"
        for permission in metadata.get("permissions", [])
    ):
        raise DriveArchiveError(
            f"Drive file {local_path.name} is publicly shared; local copies were retained."
        )
    expected_size = local_path.stat().st_size
    expected_md5 = _md5(local_path)
    if int(metadata.get("size", -1)) != expected_size:
        raise DriveArchiveError(
            f"Drive size verification failed for {local_path.name}; local copies were retained."
        )
    if metadata.get("md5Checksum") != expected_md5:
        raise DriveArchiveError(
            f"Drive checksum verification failed for {local_path.name}; local copies were retained."
        )
    return {
        "id": remote_id,
        "name": metadata.get("name", local_path.name),
        "size": expected_size,
        "md5": expected_md5,
        "sha256": _sha256(local_path),
    }


def archive_episode_to_drive(
    project_root: str | Path,
    rendered_video: str | Path,
    destination_folder_id: str = MASTER_DRIVE_FOLDER_ID,
) -> dict[str, Any]:
    project = Project.load(str(project_root))
    rendered_path = Path(rendered_video).expanduser().resolve()
    service = _drive_service(project.root)
    _require_private_folder(service, destination_folder_id)
    episode_name = _safe_name(
        project.case_info.get("episode_name") or project.name
    )
    remote_episode_id = _drive_folder(service, episode_name, destination_folder_id)
    _require_private_folder(service, remote_episode_id)
    remote_assets_id = _drive_folder(service, "assets", remote_episode_id)
    _require_private_folder(service, remote_assets_id)

    archive_fields = (
        "drive_archive_status",
        "drive_archive_folder_id",
        "drive_archive_destination_id",
        "drive_archive_verified_at",
        "private_cloud_archive_confirmed",
        "finalized",
    )
    previous_archive_state = {
        key: project.case_info.get(key) for key in archive_fields
    }
    project.case_info["drive_archive_status"] = "uploading"
    project.case_info["drive_archive_folder_id"] = remote_episode_id
    project.save()
    try:
        local_files = _local_archive_files(project, rendered_path)
        project_path = project.root / "project.json"
        manifest_entries = []

        for relative_name, local_path in local_files:
            if local_path == project_path:
                continue
            parent_id = (
                remote_assets_id if relative_name.startswith("assets/")
                else remote_episode_id
            )
            remote_name = relative_name.split("/", 1)[-1]
            result = _upload_file(service, local_path, remote_name, parent_id)
            verified = _verify_upload(service, result, local_path)
            manifest_entries.append({
                "path": relative_name,
                **verified,
            })

        verified_at = datetime.now(timezone.utc).isoformat()
        project.case_info.update({
            "drive_archive_status": "verified",
            "drive_archive_folder_id": remote_episode_id,
            "drive_archive_destination_id": destination_folder_id,
            "drive_archive_verified_at": verified_at,
            "private_cloud_archive_confirmed": True,
            "finalized": False,
        })
        project.save()
        project_result = _upload_file(
            service, project_path, project_path.name, remote_episode_id
        )
        manifest_entries.append({
            "path": "project.json",
            **_verify_upload(service, project_result, project_path),
        })

        manifest_path = project.root / "output" / "drive_archive" / "manifest.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest = {
            "episode": episode_name,
            "archive_folder_id": remote_episode_id,
            "destination_folder_id": destination_folder_id,
            "verified_at": verified_at,
            "files": manifest_entries,
        }
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        manifest_result = _upload_file(
            service, manifest_path, manifest_path.name, remote_episode_id
        )
        _verify_upload(service, manifest_result, manifest_path)
        # Archive verification alone is not delivery verification. Keep local
        # working copies until the complete destination-aware delivery gate exists.
        deleted = []
        project.save()
    except Exception:
        for key, value in previous_archive_state.items():
            if value is None:
                project.case_info.pop(key, None)
            else:
                project.case_info[key] = value
        project.save()
        raise

    return {
        "episode_name": episode_name,
        "folder_id": remote_episode_id,
        "verified_files": len(manifest_entries) + 1,
        "deleted_working_copies": len(deleted),
        "manifest_path": str(manifest_path),
    }
