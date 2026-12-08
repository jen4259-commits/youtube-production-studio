from __future__ import annotations
"""Polite public-source search, retrieval, parsing, caching, and sync helpers."""

import asyncio
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import ipaddress
import io
import json
import os
import re
from pathlib import Path
import socket
import sqlite3
import tempfile
import threading
import time
from collections.abc import Iterable as IterableABC, Mapping
from typing import Any, Callable, Iterable
from urllib.parse import unquote, urljoin, urlsplit, parse_qs
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from research import (
    DocumentCloudClient,
    GDELTClient,
    InternetArchiveClient,
    MuckRockClient,
)


USER_AGENT = (
    "YouTubeProductionStudio/2.0 "
    "(+https://github.com/jen4259-commits/youtube-production-studio/issues)"
)
DEFAULT_MAX_BYTES = 8 * 1024 * 1024
DEFAULT_CACHE_TTL_SECONDS = 24 * 60 * 60
MAX_REDIRECTS = 5
MAX_MEDIA_BYTES = 2 * 1024 * 1024 * 1024
MEDIA_TYPES = {
    "document": {"application/pdf": ".pdf"},
    "video": {
        "video/mp4": ".mp4",
        "video/quicktime": ".mov",
        "video/webm": ".webm",
        "video/x-msvideo": ".avi",
        "video/x-matroska": ".mkv",
        "video/mpeg": ".mpeg",
    },
    "audio": {
        "audio/mpeg": ".mp3",
        "audio/mp4": ".m4a",
        "audio/wav": ".wav",
        "audio/x-wav": ".wav",
        "audio/aac": ".aac",
        "audio/ogg": ".ogg",
        "audio/flac": ".flac",
    },
    "image": {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/gif": ".gif",
        "image/tiff": ".tiff",
    },
}


class SourceResearchError(RuntimeError):
    """Base error for a public source operation."""


class RateLimitedError(SourceResearchError):
    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class InvalidSourceURLError(SourceResearchError):
    pass


class SourceFetchError(SourceResearchError):
    pass


class MediaDownloadError(SourceResearchError):
    pass


class MalformedSourceError(SourceResearchError):
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _stable_id(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def _retry_after_seconds(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


@dataclass
class ResearchSource:
    source_id: str
    title: str
    url: str
    source_type: str = "web"
    publisher: str = ""
    snippet: str = ""
    published_at: str = ""
    content: str = ""
    tables: list[list[dict[str, str]]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    verified: bool = False
    rights_status: str = "unverified"
    sync_status: str = "local"
    remote_id: str = ""
    fetched_at: str = ""
    updated_at: str = field(default_factory=_utc_now)

    @classmethod
    def from_search_result(cls, record: dict[str, Any]) -> "ResearchSource":
        url = str(record.get("url") or "").strip()
        if not url:
            raise MalformedSourceError("Search result has no URL.")
        return cls(
            source_id=_stable_id(url),
            title=str(record.get("title") or url),
            url=url,
            source_type=str(record.get("source_type") or "web"),
            publisher=str(record.get("publisher") or ""),
            snippet=str(record.get("snippet") or ""),
            published_at=str(record.get("date") or record.get("published_at") or ""),
            metadata={
                key: value
                for key, value in record.items()
                if key not in {
                    "url", "title", "source_type", "publisher", "snippet",
                    "date", "published_at",
                }
            },
        )


@dataclass
class ProviderSearchResult:
    provider: str
    sources: list[ResearchSource] = field(default_factory=list)
    error: str = ""


@dataclass
class ResearchReport:
    query: str
    sources: list[ResearchSource] = field(default_factory=list)
    provider_errors: dict[str, str] = field(default_factory=dict)


@dataclass
class EpisodeResearchResult:
    report: ResearchReport
    scenes: list[dict[str, Any]]


class SourceCache:
    """SQLite cache with editable source metadata and an explicit sync marker."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS research_sources (
                    source_id TEXT PRIMARY KEY,
                    url TEXT NOT NULL UNIQUE,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    fetched_at TEXT NOT NULL DEFAULT '',
                    sync_status TEXT NOT NULL DEFAULT 'local',
                    remote_id TEXT NOT NULL DEFAULT ''
                )
                """
            )

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _to_source(payload: str) -> ResearchSource:
        try:
            data = json.loads(payload)
            data.setdefault("tables", [])
            data.setdefault("metadata", {})
            return ResearchSource(**data)
        except (json.JSONDecodeError, TypeError) as exc:
            raise MalformedSourceError("Cached source record is malformed.") from exc

    def get(self, url: str) -> ResearchSource | None:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM research_sources WHERE url = ?",
                (url,),
            ).fetchone()
        return self._to_source(row[0]) if row else None

    def upsert(self, source: ResearchSource, preserve_existing: bool = True) -> ResearchSource:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM research_sources WHERE url = ?",
                (source.url,),
            ).fetchone()
            if row and preserve_existing:
                previous = self._to_source(row[0])
                source.content = source.content or previous.content
                source.tables = source.tables or previous.tables
                source.fetched_at = source.fetched_at or previous.fetched_at
                source.verified = source.verified or previous.verified
                if source.rights_status == "unverified":
                    source.rights_status = previous.rights_status
                source.metadata = {**previous.metadata, **source.metadata}
                if source.sync_status == "local":
                    source.sync_status = previous.sync_status
                source.remote_id = source.remote_id or previous.remote_id
        source.updated_at = _utc_now()
        payload = json.dumps(asdict(source), ensure_ascii=False)
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO research_sources
                    (source_id, url, payload, updated_at, fetched_at, sync_status, remote_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(url) DO UPDATE SET
                    source_id = excluded.source_id,
                    payload = excluded.payload,
                    updated_at = excluded.updated_at,
                    fetched_at = excluded.fetched_at,
                    sync_status = excluded.sync_status,
                    remote_id = excluded.remote_id
                """,
                (
                    source.source_id,
                    source.url,
                    payload,
                    source.updated_at,
                    source.fetched_at,
                    source.sync_status,
                    source.remote_id,
                ),
            )
        return source

    def update(self, url: str, **fields) -> ResearchSource:
        source = self.get(url)
        if source is None:
            raise KeyError(f"No cached source for {url}")
        allowed = {
            "title", "publisher", "snippet", "published_at", "content", "tables",
            "verified", "rights_status", "metadata", "sync_status",
        }
        unknown = set(fields) - allowed
        if unknown:
            raise ValueError(f"Unsupported source field(s): {', '.join(sorted(unknown))}")
        if "rights_status" in fields and fields["rights_status"] not in {
            "unverified", "owned", "licensed", "public_domain", "authorized", "not_cleared",
        }:
            raise ValueError("Invalid source rights status.")
        if "sync_status" in fields and fields["sync_status"] not in {"local", "synced"}:
            raise ValueError("Sync status must be 'local' or 'synced'.")
        for key, value in fields.items():
            setattr(source, key, value)
        if "sync_status" not in fields:
            source.sync_status = "local"
        return self.upsert(source, preserve_existing=False)

    def dirty_sources(self) -> list[ResearchSource]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """
                SELECT payload FROM research_sources
                WHERE sync_status != 'synced'
                ORDER BY updated_at
                """
            ).fetchall()
        return [self._to_source(row[0]) for row in rows]

    def mark_synced(self, url: str, remote_id: str = "") -> ResearchSource:
        source = self.get(url)
        if source is None:
            raise KeyError(f"No cached source for {url}")
        source.sync_status = "synced"
        source.remote_id = remote_id
        return self.upsert(source)

    def sync(self, sink: Callable[[ResearchSource], str | None]) -> list[ResearchSource]:
        """Send dirty records to a caller-provided sync target; failures are explicit."""
        synced = []
        for source in self.dirty_sources():
            remote_id = sink(source)
            synced.append(self.mark_synced(source.url, str(remote_id or "")))
        return synced


def search_recent_news(query: str, rows: int, *, historical: bool = False):
    """Public RSS search as a discovery lead, never proof or reuse permission."""
    from google_query import SearchQuery
    rule = SearchQuery(query)
    with requests.get("https://www.bing.com/news/search",
                      params={"q": query, "format": "rss", "mkt": "en-US"},
                      headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml"},
                      timeout=(5, 15), stream=True) as response:
        if response.status_code == 429:
            raise RateLimitedError("News RSS rate limited.", _retry_after_seconds(response.headers.get("Retry-After")))
        response.raise_for_status()
        body = bytearray()
        for chunk in response.iter_content(65536):
            body.extend(chunk)
            if len(body) > 2 * 1024 * 1024:
                raise SourceFetchError("News RSS exceeds size limit.")
    root = ElementTree.fromstring(bytes(body))
    if root.tag != "rss":
        raise SourceFetchError("News provider did not return an RSS feed.")
    records = []
    for item in root.findall("./channel/item"):
        url = (item.findtext("link") or "").strip()
        parsed = urlsplit(url)
        # Bing RSS sometimes supplies a normal outbound URL as a link parameter.
        if parsed.hostname in {"bing.com", "www.bing.com"}:
            url = parse_qs(parsed.query).get("url", [""])[0]
        parsed = urlsplit(url)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname:
            continue
        published = item.findtext("pubDate") or ""
        try:
            age = (datetime.now(timezone.utc) - parsedate_to_datetime(published)).total_seconds()
            if age < 0 or (not historical and not rule.has_date and age > 14 * 86400):
                continue
        except (ValueError, TypeError, OverflowError):
            continue
        publisher = next((child.text or "" for child in item
                          if child.tag.rsplit("}", 1)[-1].lower() == "source"), "")
        records.append({"title": item.findtext("title") or url, "url": url,
                        "publisher": publisher, "date": published,
                        "source_type": "Historical news discovery RSS" if historical else "Recent news RSS"})
        if len(records) >= rows:
            break
    return records


class SourceResearchEngine:
    """Search configured registries and fetch public pages without bypassing access controls."""

    def __init__(
        self,
        cache_path: str | Path = "research-cache.sqlite3",
        providers: dict[str, Callable[[str, int], Iterable[dict[str, Any]]]] | None = None,
        max_workers: int = 3,
        max_bytes: int = DEFAULT_MAX_BYTES,
        cache_ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS,
        per_host_delay: float = 0.5,
    ):
        self.cache = SourceCache(cache_path)
        self.providers = providers if providers is not None else self.default_providers()
        self.max_workers = max(1, int(max_workers))
        self.max_bytes = max(1024, int(max_bytes))
        self.cache_ttl_seconds = max(0, int(cache_ttl_seconds))
        self.per_host_delay = max(0.0, float(per_host_delay))
        self._host_locks_guard = threading.Lock()
        self._host_locks: dict[str, threading.Lock] = {}
        self._host_last_request: dict[str, float] = {}
        # Respect denied/rate-limited origins across successive research lanes.
        self._research_blocked_until: dict[str, float] = {}
        self._executor = ThreadPoolExecutor(
            max_workers=self.max_workers,
            thread_name_prefix="source-research",
        )

    @staticmethod
    def default_providers():
        from public_collections import archive_media, commons, library_of_congress, collection_search, national_archives, courtlistener
        return {
            "archive_media": archive_media,
            "wikimedia_commons": commons,
            "library_of_congress": library_of_congress,
            "dedicated_collections": collection_search,
            "national_archives": national_archives,
            "courtlistener": courtlistener,
            "internet_archive": lambda query, rows: InternetArchiveClient().search(query, rows),
            "documentcloud": lambda query, rows: DocumentCloudClient().search(query, rows),
            "muckrock": lambda query, rows: MuckRockClient().search(query, rows),
            "gdelt": lambda query, rows: GDELTClient().search(query, rows),
            "recent_news": search_recent_news,
            "historical_news": lambda query, rows: search_recent_news(query, rows, historical=True),
        }

    def register_provider(
        self,
        name: str,
        searcher: Callable[[str, int], Iterable[dict[str, Any]]],
    ):
        if not name.strip():
            raise ValueError("Provider name cannot be empty.")
        self.providers[name.strip()] = searcher

    def search(
        self,
        query: str,
        providers: Iterable[str] | None = None,
        rows_per_provider: int = 10,
    ) -> ResearchReport:
        query = query.strip()
        if not query:
            raise ValueError("Enter a search term.")
        if not 1 <= int(rows_per_provider) <= 50:
            raise ValueError("Search result count must be between 1 and 50.")

        selected = list(providers) if providers is not None else list(self.providers)
        unknown = set(selected) - set(self.providers)
        if unknown:
            raise ValueError(f"Unknown search provider(s): {', '.join(sorted(unknown))}")

        report = ResearchReport(query=query)
        futures = {
            self._executor.submit(self.providers[name], query, int(rows_per_provider)): name
            for name in selected
        }
        seen_urls = set()
        for future in as_completed(futures):
            provider = futures[future]
            try:
                records = future.result()
                if (
                    not isinstance(records, IterableABC)
                    or isinstance(records, (Mapping, str, bytes))
                ):
                    raise MalformedSourceError(f"{provider} returned a non-list response.")
                for record in records:
                    if not isinstance(record, dict):
                        continue
                    try:
                        source = ResearchSource.from_search_result(record)
                    except MalformedSourceError:
                        continue
                    if source.url in seen_urls:
                        continue
                    seen_urls.add(source.url)
                    self.cache.upsert(source)
                    report.sources.append(source)
            except Exception as exc:
                report.provider_errors[provider] = f"{type(exc).__name__}: {exc}"
        report.sources.sort(key=lambda source: (source.source_type, source.title.casefold()))
        return report

    async def asearch(self, *args, **kwargs) -> ResearchReport:
        return await asyncio.to_thread(self.search, *args, **kwargs)

    @staticmethod
    def _validate_public_url(url: str):
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise InvalidSourceURLError("Only absolute HTTP or HTTPS source URLs are supported.")
        if parsed.username or parsed.password:
            raise InvalidSourceURLError("Source URLs must not contain embedded credentials.")
        try:
            port = parsed.port
        except ValueError as exc:
            raise InvalidSourceURLError("Source URL has an invalid port.") from exc
        if port not in (None, 80, 443):
            raise InvalidSourceURLError("Only standard HTTP and HTTPS ports are supported.")

        hostname = parsed.hostname.rstrip(".")
        try:
            addresses = {
                item[4][0]
                for item in socket.getaddrinfo(hostname, port or (443 if parsed.scheme == "https" else 80))
            }
        except OSError as exc:
            raise SourceFetchError(f"Could not resolve source host: {exc}") from exc
        if not addresses:
            raise SourceFetchError("Source hostname did not resolve to an address.")
        for address in addresses:
            try:
                if not ipaddress.ip_address(address).is_global:
                    raise InvalidSourceURLError("Private or non-public source hosts are not allowed.")
            except ValueError as exc:
                raise InvalidSourceURLError("Source hostname resolved to an invalid address.") from exc
        return parsed

    def check_link(self, url: str) -> dict[str, Any]:
        """Check public URL availability without retrieving its response body."""
        checked_at = _utc_now()
        current_url = url
        http_status = 0
        try:
            for redirect_count in range(MAX_REDIRECTS + 1):
                current = self._validate_public_url(current_url)
                self._wait_for_host(current.hostname or "")
                response = requests.head(
                    current_url,
                    headers={"User-Agent": USER_AGENT},
                    timeout=(5, 10),
                    allow_redirects=False,
                    stream=True,
                )
                try:
                    http_status = response.status_code
                    if http_status in {301, 302, 303, 307, 308}:
                        location = response.headers.get("Location")
                        if not location or redirect_count >= MAX_REDIRECTS:
                            return {
                                "url": url,
                                "status": "check_manually",
                                "http_status": http_status,
                                "checked_at": checked_at,
                                "detail": "Redirect could not be followed safely.",
                            }
                        current_url = urljoin(current_url, location)
                        continue
                    if 200 <= http_status < 400:
                        status = "available"
                        detail = "The link responded; its content and claims were not reviewed."
                    elif http_status in {404, 410}:
                        status = "not_found"
                        detail = f"The server returned HTTP {http_status}."
                    else:
                        status = "check_manually"
                        detail = f"The server returned HTTP {http_status}; check the link manually."
                    return {
                        "url": url,
                        "status": status,
                        "http_status": http_status,
                        "checked_at": checked_at,
                        "detail": detail,
                    }
                finally:
                    response.close()
            return {
                "url": url,
                "status": "check_manually",
                "http_status": http_status,
                "checked_at": checked_at,
                "detail": "The link exceeded the redirect limit.",
            }
        except (InvalidSourceURLError, SourceFetchError, requests.RequestException):
            return {
                "url": url,
                "status": "check_manually",
                "http_status": http_status,
                "checked_at": checked_at,
                "detail": "Automatic availability check failed; open the link manually.",
            }

    def check_links(self, urls: Iterable[str]) -> list[dict[str, Any]]:
        unique_urls = list(dict.fromkeys(str(url) for url in urls))
        futures = {
            self._executor.submit(self.check_link, url): url
            for url in unique_urls
        }
        results = {}
        for future in as_completed(futures):
            url = futures[future]
            try:
                results[url] = future.result()
            except Exception:
                results[url] = {
                    "url": url,
                    "status": "check_manually",
                    "http_status": 0,
                    "checked_at": _utc_now(),
                    "detail": "Automatic availability check failed; open the link manually.",
                }
        return [results[url] for url in unique_urls]

    def _wait_for_host(self, hostname: str):
        with self._host_locks_guard:
            host_lock = self._host_locks.setdefault(hostname, threading.Lock())
        with host_lock:
            elapsed = time.monotonic() - self._host_last_request.get(hostname, 0)
            wait = self.per_host_delay - elapsed
            if wait > 0:
                time.sleep(wait)
            self._host_last_request[hostname] = time.monotonic()

    def fetch(self, url: str, force: bool = False) -> ResearchSource:
        cached = self.cache.get(url)
        if cached and cached.content and not force and cached.fetched_at:
            try:
                fetched_at = datetime.fromisoformat(cached.fetched_at)
                age = (datetime.now(timezone.utc) - fetched_at).total_seconds()
                if age <= self.cache_ttl_seconds:
                    return cached
            except ValueError:
                pass

        self._validate_public_url(url)
        current_url = url
        body = b""
        headers = {}
        for redirect_count in range(MAX_REDIRECTS + 1):
            current = self._validate_public_url(current_url)
            self._wait_for_host(current.hostname or "")
            try:
                with requests.get(
                    current_url,
                    headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/pdf,application/json,text/csv;q=0.9,*/*;q=0.5"},
                    timeout=(5, 15),
                    stream=True,
                    allow_redirects=False,
                ) as response:
                    if response.status_code == 429:
                        raise RateLimitedError(
                            f"Source host rate-limited the request for {current_url}.",
                            _retry_after_seconds(response.headers.get("Retry-After")),
                        )
                    if response.is_redirect or response.is_permanent_redirect:
                        location = response.headers.get("Location")
                        if not location or redirect_count >= MAX_REDIRECTS:
                            raise SourceFetchError("Source returned an invalid or excessive redirect.")
                        current_url = urljoin(current_url, location)
                        continue
                    response.raise_for_status()
                    headers = dict(response.headers)
                    chunks = []
                    size = 0
                    for chunk in response.iter_content(chunk_size=64 * 1024):
                        if not chunk:
                            continue
                        size += len(chunk)
                        if size > self.max_bytes:
                            raise SourceFetchError(
                                f"Source exceeds the {self.max_bytes}-byte retrieval limit."
                            )
                        chunks.append(chunk)
                    body = b"".join(chunks)
                    break
            except RateLimitedError:
                raise
            except requests.Timeout as exc:
                raise SourceFetchError(f"Source request timed out: {current_url}") from exc
            except requests.RequestException as exc:
                raise SourceFetchError(f"Could not fetch source {current_url}: {exc}") from exc
        else:
            raise SourceFetchError("Source exceeded the redirect limit.")

        content_type = headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        source = cached or ResearchSource(
            source_id=_stable_id(url),
            title=url,
            url=url,
        )
        previous_metadata = dict(source.metadata)
        source.content, source.tables, parsed_metadata = self._parse_body(
            body,
            content_type,
            current_url,
        )
        source.metadata = {**previous_metadata, **parsed_metadata}
        source.metadata["media_candidates"] = list(dict.fromkeys(
            previous_metadata.get("media_candidates", []) + parsed_metadata.get("media_candidates", [])))
        source.metadata.update({
            "content_type": content_type,
            "final_url": current_url,
            "http_status": 200,
            "content_bytes": len(body),
        })
        source.fetched_at = _utc_now()
        return self.cache.upsert(source)

    def download_media(
        self,
        url: str,
        destination_dir: str | Path,
        asset_type: str,
        max_bytes: int = MAX_MEDIA_BYTES,
    ) -> Path:
        """Download a direct public media URL after the caller has confirmed reuse rights."""
        if asset_type not in MEDIA_TYPES:
            raise ValueError("Media type must be video, audio, image, or document.")
        if int(max_bytes) <= 0:
            raise ValueError("Media download size limit must be positive.")

        current_url = url
        response_headers = {}
        body_path = None
        for redirect_count in range(MAX_REDIRECTS + 1):
            current = self._validate_public_url(current_url)
            self._wait_for_host(current.hostname or "")
            try:
                response = requests.get(
                    current_url,
                    headers={
                        "User-Agent": USER_AGENT,
                        "Accept": ", ".join(MEDIA_TYPES[asset_type]),
                    },
                    timeout=(10, 60),
                    stream=True,
                    allow_redirects=False,
                )
            except requests.Timeout as exc:
                raise MediaDownloadError(f"Media download timed out: {current_url}") from exc
            except requests.RequestException as exc:
                raise MediaDownloadError(f"Could not download media: {exc}") from exc

            with response:
                if response.status_code == 429:
                    raise RateLimitedError(
                        f"Media host rate-limited the request for {current_url}.",
                        _retry_after_seconds(response.headers.get("Retry-After")),
                    )
                if response.is_redirect or response.is_permanent_redirect:
                    location = response.headers.get("Location")
                    if not location or redirect_count >= MAX_REDIRECTS:
                        raise MediaDownloadError("Media host returned an invalid or excessive redirect.")
                    current_url = urljoin(current_url, location)
                    continue
                try:
                    response.raise_for_status()
                except requests.RequestException as exc:
                    raise MediaDownloadError(
                        f"Media host returned HTTP {response.status_code}."
                    ) from exc

                content_type = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
                extension = MEDIA_TYPES[asset_type].get(content_type)
                if extension is None:
                    raise MediaDownloadError(
                        f"Expected {asset_type} media but host returned "
                        f"{content_type or 'an unknown content type'}."
                    )
                content_length = response.headers.get("Content-Length")
                if content_length:
                    try:
                        if int(content_length) > max_bytes:
                            raise MediaDownloadError(
                                f"Media exceeds the {max_bytes}-byte download limit."
                            )
                    except ValueError:
                        raise MediaDownloadError("Media host returned an invalid content length.")

                destination = Path(destination_dir)
                destination.mkdir(parents=True, exist_ok=True)
                file_descriptor, temporary_path = tempfile.mkstemp(
                    prefix=".media-download-",
                    suffix=extension,
                    dir=destination,
                )
                body_path = Path(temporary_path)
                size = 0
                try:
                    with os.fdopen(file_descriptor, "wb") as downloaded:
                        for chunk in response.iter_content(chunk_size=1024 * 1024):
                            if not chunk:
                                continue
                            size += len(chunk)
                            if size > max_bytes:
                                raise MediaDownloadError(
                                    f"Media exceeds the {max_bytes}-byte download limit."
                                )
                            downloaded.write(chunk)
                    if size == 0:
                        raise MediaDownloadError("Media host returned an empty file.")
                    response_headers = dict(response.headers)
                except Exception:
                    body_path.unlink(missing_ok=True)
                    raise
                break
        else:
            raise MediaDownloadError("Media host exceeded the redirect limit.")

        disposition = response_headers.get("Content-Disposition", "")
        filename = ""
        for part in disposition.split(";"):
            part = part.strip()
            if part.lower().startswith("filename="):
                filename = part.split("=", 1)[1].strip().strip('"')
                break
        if filename:
            filename = Path(unquote(filename)).name
        if not filename or Path(filename).suffix.lower() != body_path.suffix:
            parsed_name = Path(urlsplit(current_url).path).name
            filename = Path(unquote(parsed_name)).stem or f"downloaded-{asset_type}"
            filename = f"{filename}{body_path.suffix}"
        safe_stem = Path(filename).stem.replace("/", "_").replace("\\", "_").strip(". ")
        body_path.rename(body_path.with_name(f"{safe_stem or 'downloaded-media'}{body_path.suffix}"))
        return body_path.with_name(f"{safe_stem or 'downloaded-media'}{body_path.suffix}")

    @staticmethod
    def _parse_body(body: bytes, content_type: str, url: str):
        # File extensions are not proof of the actual response format.
        header = body[:1024].lstrip().lower()
        html = content_type in {"text/html", "application/xhtml+xml"} or header.startswith((b"<!doctype html", b"<html"))
        pdf = b"%PDF-" in body[:1024]
        if content_type == "application/pdf" and not pdf:
            raise MalformedSourceError("Expected PDF bytes; response did not contain a PDF header.")
        if pdf or (urlsplit(url).path.lower().endswith(".pdf") and not html):
            if not pdf:
                raise MalformedSourceError("Expected PDF bytes; response did not contain a PDF header.")
            try:
                reader = PdfReader(io.BytesIO(body), strict=False)
                text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
            except Exception as exc:
                raise MalformedSourceError(f"Could not parse PDF source: {exc}") from exc
            return text, [], {"page_count": len(reader.pages), "format": "pdf"}

        decoded = body.decode("utf-8", errors="replace")
        if content_type in {"application/json", "application/ld+json"} or url.lower().endswith(".json"):
            try:
                data = json.loads(decoded)
            except json.JSONDecodeError as exc:
                raise MalformedSourceError("Source returned malformed JSON.") from exc
            return json.dumps(data, ensure_ascii=False, indent=2), [], {"format": "json"}

        if content_type in {"text/csv", "application/csv"} or url.lower().endswith(".csv"):
            try:
                rows = list(csv.DictReader(io.StringIO(decoded)))
            except csv.Error as exc:
                raise MalformedSourceError(f"Could not parse CSV source: {exc}") from exc
            return decoded, [rows], {"format": "csv", "row_count": len(rows)}

        if html or "<html" in decoded[:1000].lower():
            soup = BeautifulSoup(decoded, "html.parser")
            media_candidates = []
            image_leads = []
            for img in soup.find_all("img"):
                raw = img.get("src") or img.get("data-src") or ""
                fig = img.find_parent("figure")
                caption = fig.find("figcaption") if fig else None
                label = " ".join(filter(None,[img.get("alt",""), caption.get_text(" ",strip=True) if caption else ""]))
                try:
                    candidate = urljoin(url,raw)
                    parsed = urlsplit(candidate)
                except ValueError:
                    continue
                if raw and label and parsed.scheme in {"http","https"} and parsed.hostname:
                    image_leads.append({"url":candidate,"label":label[:350]})
                if len(image_leads)>=30: break
            for element in soup.find_all(["video", "audio", "source", "a", "img", "iframe", "meta"]):
                raw = element.get("src") or element.get("href") or ""
                if element.name == "meta" and str(element.get("property","")).lower() in {"og:video", "og:video:url", "og:video:secure_url"}:
                    raw = element.get("content","")
                if not raw:
                    continue
                candidate = urljoin(url, raw)
                try:
                    parsed = urlsplit(candidate)
                except ValueError:
                    continue
                if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                    continue
                direct = parsed.path.lower().endswith((".mp4", ".mov", ".webm", ".mkv", ".m4v", ".mp3", ".wav", ".pdf", ".jpg", ".png", ".webp"))
                embedded = parsed.hostname in {"www.youtube.com","youtube.com","youtu.be","vimeo.com","player.vimeo.com","archive.org"} and (element.name == "iframe" or any(p in parsed.path for p in ("/watch","/embed/","/video/","/details/")) or parsed.hostname == "youtu.be")
                if not (direct or embedded):
                    continue
                if candidate not in media_candidates:
                    media_candidates.append(candidate)
                if len(media_candidates) >= 30:
                    break
            for element in soup(["script", "style", "nav", "footer", "noscript", "svg"]):
                element.decompose()
            tables = []
            for table in soup.find_all("table"):
                rows = [
                    [cell.get_text(" ", strip=True) for cell in row.find_all(["th", "td"])]
                    for row in table.find_all("tr")
                ]
                rows = [row for row in rows if row]
                if not rows:
                    continue
                headers = rows[0]
                body_rows = rows[1:] if table.find("th") else rows
                tables.append([
                    {
                        headers[index] or f"column_{index + 1}": value
                        for index, value in enumerate(row)
                    }
                    for row in body_rows
                ])
            for table in soup.find_all("table"):
                table.decompose()
            text = soup.get_text(separator=" ", strip=True)
            return text, tables, {
                "format": "html",
                "title": soup.title.get_text(" ", strip=True) if soup.title else "",
                "table_count": len(tables),
                "media_candidates": media_candidates,
                "image_leads": image_leads,
            }

        return decoded.strip(), [], {"format": content_type or "text"}

    async def afetch(self, url: str, force: bool = False) -> ResearchSource:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, lambda: self.fetch(url, force=force))

    async def fetch_many(self, urls: Iterable[str], force: bool = False) -> list[ResearchSource | dict[str, str]]:
        url_list = list(urls)
        tasks = [self.afetch(url, force=force) for url in url_list]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        normalized = []
        for url, result in zip(url_list, results):
            if isinstance(result, Exception):
                normalized.append({
                    "url": str(url),
                    "status": "error",
                    "error": f"{type(result).__name__}: {result}",
                })
            else:
                normalized.append(result)
        return normalized

    async def research_topic(
        self,
        query: str,
        providers: Iterable[str] | None = None,
        rows_per_provider: int = 5,
    ) -> ResearchReport:
        report = await self.asearch(
            query,
            providers=providers,
            rows_per_provider=rows_per_provider,
        )
        # Spread the fetch budget across origins. A provider cannot monopolize it
        # with dozens of URLs, and forbidden/rate-limited hosts are not retried.
        groups = {}
        for source in report.sources:
            host = (urlsplit(source.url).hostname or "").lower()
            groups.setdefault(host, []).append(source.url)
        fetched = []
        failed = []
        now = time.monotonic()
        self._research_blocked_until = {host: until for host, until in self._research_blocked_until.items() if until > now}
        blocked_hosts = set(self._research_blocked_until)
        for host, urls in groups.items():
            if host in blocked_hosts:
                failed.extend({"url": url, "status": "skipped", "error": "Origin temporarily deferred after an earlier forbidden or rate-limited response."} for url in urls)
        budget = 16
        for _ in range(4):
            wave = [(host, urls.pop(0)) for host, urls in groups.items()
                    if urls and host not in blocked_hosts][:budget]
            if not wave:
                break
            budget -= len(wave)
            results = await self.fetch_many(url for _, url in wave)
            for (host, _url), result in zip(wave, results):
                fetched.append(result)
                if isinstance(result, dict):
                    failed.append(result)
                    error = result.get("error", "").lower()
                    if "403" in error or "429" in error or "ratelimited" in error or "rate-limited" in error:
                        blocked_hosts.add(host)
                        # Cool down for this scan rather than retry every keyword.
                        self._research_blocked_until[host] = time.monotonic() + 900
            if budget <= 0:
                break
        if failed:
            report.provider_errors["fetch"] = json.dumps(failed, ensure_ascii=False)
        retrieved = [result for result in fetched if isinstance(result, ResearchSource)]
        present = {source.url for source in retrieved}
        # Preserve public API media listings even when a landing page is
        # inaccessible. Do not turn snippets into fetched document text.
        for lead in report.sources:
            if lead.url not in present and lead.metadata.get("media_candidates"):
                lead.metadata["landing_page_unconfirmed"] = True
                retrieved.append(lead)
        report.sources = retrieved
        return report

    def close(self):
        self._executor.shutdown(wait=True, cancel_futures=True)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False


def summarize_findings(sources: Iterable[ResearchSource], client, question: str = ""):
    """Request a source-cited summary; every cited ID must refer to an input record."""
    records = list(sources)
    if not records:
        raise ValueError("Provide at least one source to summarize.")
    if not hasattr(client, "summarize_findings"):
        raise TypeError("Summary client must implement summarize_findings(sources, question).")
    result = client.summarize_findings(records, question)
    known_ids = {source.source_id for source in records}
    for finding in result.get("findings", []):
        source_ids = finding.get("source_ids", [])
        if not isinstance(source_ids, list) or set(source_ids) - known_ids:
            raise MalformedSourceError("Summary cited a source that was not provided.")
    return result


async def research_and_draft_episode(
    engine: SourceResearchEngine,
    client,
    project,
    instruction: str,
    query: str | None = None,
    providers: Iterable[str] | None = None,
    rows_per_provider: int = 4,
    max_sources_for_ai: int = 10,
    seed_urls: Iterable[str] = (),
    strict_seed_only: bool = False,
    staged_local: bool = False,
    progress=None,
) -> EpisodeResearchResult:
    """Search, fetch, and draft scenes from retrieved source text without downloading media."""
    if not instruction.strip():
        raise ValueError("Enter an episode instruction.")
    if not 1 <= int(max_sources_for_ai) <= 20:
        raise ValueError("AI source limit must be between 1 and 20.")

    lower = instruction.strip().lower()
    is_creative = any(
        kw in lower
        for kw in (
            "animate", "animated", "cartoon", "sitcom", "family guy",
            "simpson", "american dad", "talking animal", "poodle", "bulldog",
            "ferret", "cat", "dog", "coder", "coding", "ai pet", "comedy",
        )
    )

    # Direct public links in a quick prompt are research seeds, not search words.
    # When at least two explicit links supply text, isolate this test from noisy
    # registry results. This never marks claims or media rights as verified.
    prompt_urls = list(dict.fromkeys(
        match.rstrip(".,);]") for match in re.findall(r"https?://[^\s<>]+", instruction)
    ))[:8]
    search_query = re.sub(r"https?://[^\s<>]+", "", query or instruction).strip(" ,;\n")
    search_query = search_query or str(getattr(project, "name", "") or "").strip()
    report = ResearchReport(query=search_query)
    if prompt_urls:
        direct = await engine.fetch_many(prompt_urls)
        report.sources = [item for item in direct if isinstance(item, ResearchSource) and item.content.strip()]
        failures = [item for item in direct if isinstance(item, dict)]
        if failures:
            report.provider_errors["direct_sources"] = json.dumps(failures, ensure_ascii=False)
    if not strict_seed_only and len(report.sources) < 2 and search_query:
        if staged_local and providers is None and not is_creative:
            from evidence_discovery import search_evidence
            searched = await search_evidence(engine,search_query,expanded=True,rows=rows_per_provider,progress=progress)
        else:
            searched = await engine.research_topic(
                search_query, providers=providers, rows_per_provider=rows_per_provider,
            )
        if not prompt_urls:
            report = searched
        else:
            known = {source.url for source in report.sources}
            report.sources.extend(source for source in searched.sources if source.url not in known)
            report.provider_errors.update(searched.provider_errors)
    existing_urls = {source.url for source in report.sources}
    urls_to_fetch = list(dict.fromkeys(
        str(url).strip()
        for url in seed_urls
        if str(url).strip() and str(url).strip() not in existing_urls
    ))
    if urls_to_fetch:
        seed_results = await engine.fetch_many(urls_to_fetch)
        failed_seeds = []
        seeded_sources = []
        for source in seed_results:
            if isinstance(source, dict):
                failed_seeds.append(source)
            elif source.url not in existing_urls:
                seeded_sources.append(source)
                existing_urls.add(source.url)
        report.sources = seeded_sources + report.sources
        if failed_seeds:
            report.provider_errors["tracker_leads"] = json.dumps(
                failed_seeds,
                ensure_ascii=False,
            )

    usable_sources = [
        source for source in report.sources if source.content.strip()
    ][:int(max_sources_for_ai)]
    # A bounded second pass uses a separate recent-news provider rather than
    # repeatedly sending requests to archives that already denied access.
    if not strict_seed_only and not usable_sources and not is_creative and providers is None and "recent_news" in getattr(engine, "providers", {}):
        terms = [part.strip() for part in search_query.split(",") if part.strip()]
        alternatives = terms[:3] if len(terms) > 1 else []
        # A single coherent case should be supplied when drafting. Broad
        # discovery queries are not safe to turn into a mixed-case script.
        for term in alternatives:
            fallback = await engine.research_topic(term, providers=["recent_news"], rows_per_provider=3)
            report.provider_errors.update({f"fallback:{term}:{name}": error
                                           for name, error in fallback.provider_errors.items()})
            candidates = [source for source in fallback.sources if source.content.strip()]
            if candidates:
                report.sources.extend(candidates)
                usable_sources = candidates[:int(max_sources_for_ai)]
                break
        if alternatives and usable_sources:
            # The fetch cache retains these leads; expose candidate titles and URLs
            # in the recovery message rather than generating a mixed-case script.
            leads = "\n".join(f"- {source.title}: {source.url}" for source in usable_sources[:5])
            raise SourceResearchError(
                "Current news leads found after archive failures. Select a specific case name "
                "and add its official source links before drafting; broad discovery terms may mix cases.\n"
                + leads
            )
    if not usable_sources and not is_creative:
        if report.provider_errors:
            details = "; ".join(
                f"{name}: {error}" for name, error in report.provider_errors.items()
            )
            raise SourceResearchError(
                f"No source text could be retrieved. Search/fetch details: {details}"
            )
        raise SourceResearchError(
            "No searchable source text was retrieved. Try a more specific case name "
            "or add source links to the project first."
        )
    if (strict_seed_only or staged_local) and usable_sources and hasattr(client, "_generate_json"):
        # Radar projects use the bounded local documentary writer, rather than
        # a single huge outline prompt. Keep the standard client path for other workflows.
        from staged_documentary import draft_sections
        scenes, gaps = draft_sections(client, project, instruction, usable_sources, progress)
        if gaps:
            report.provider_errors["editorial_gaps"] = "; ".join(gaps)
    else:
        if progress:
            progress("Writing a sourced episode draft.")
        scenes = client.draft_episode(
            project,
            instruction,
            research_sources=usable_sources,
        )
    return EpisodeResearchResult(report=report, scenes=scenes)
