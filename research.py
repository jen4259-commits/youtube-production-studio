from __future__ import annotations
import json
import os
import re
import time
import threading
from collections import deque
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

from credentials import CredentialStoreError, load_api_key


class ResearchServiceError(RuntimeError):
    pass


class ResearchRateLimitError(ResearchServiceError):
    def __init__(self, service: str, retry_after: str = ""):
        message = f"{service} rate limit exceeded."
        if retry_after:
            message += f" Retry-After: {retry_after}."
        super().__init__(message)


def _configured_api_key(value: str | None) -> str | None:
    if not value:
        return None
    key = value.strip()
    if not key or key.casefold() in {
        "your_api_key",
        "your api key",
        "replace_me",
        "replace with your api key",
    } or (key.startswith("<") and key.endswith(">")):
        return None
    return key


def _resolve_api_key(
    provider: str,
    explicit_key: str | None,
    environment_names: tuple[str, ...],
) -> str | None:
    if explicit_key is not None:
        return _configured_api_key(explicit_key)
    for environment_name in environment_names:
        key = _configured_api_key(os.environ.get(environment_name))
        if key:
            return key
    try:
        return _configured_api_key(load_api_key(provider))
    except CredentialStoreError as exc:
        raise ResearchServiceError(str(exc)) from exc


def _api_http_error_message(service: str, status: int) -> str:
    if status in {401, 403}:
        return (
            f"{service} rejected the API credentials (HTTP {status}). Check that the key is "
            "real, active, and enabled for API use. The response body is hidden to protect keys."
        )
    if status == 429:
        return f"{service} rate limit or usage quota was reached (HTTP 429)."
    if status >= 500:
        return f"{service} is temporarily unavailable (HTTP {status}). Try again later."
    return f"{service} rejected the API request (HTTP {status}). Check the model and request settings."


class InternetArchiveClient:
    SEARCH_URL = "https://archive.org/advancedsearch.php"

    def __init__(self, timeout: int = 20):
        self.timeout = timeout

    def search(self, query: str, rows: int = 10):
        query = query.strip()
        if not query:
            raise ValueError("Enter a search term.")
        if not 1 <= int(rows) <= 50:
            raise ValueError("Search result count must be between 1 and 50.")

        params = [
            ("q", query),
            ("fl[]", "identifier"),
            ("fl[]", "title"),
            ("fl[]", "creator"),
            ("fl[]", "date"),
            ("fl[]", "mediatype"),
            ("rows", str(int(rows))),
            ("output", "json"),
        ]
        request = Request(
            f"{self.SEARCH_URL}?{urlencode(params)}",
            headers={"User-Agent": "YouTubeProductionStudio/2.0"},
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 429:
                raise ResearchRateLimitError("Internet Archive", exc.headers.get("Retry-After", "")) from exc
            raise ResearchServiceError(
                f"Internet Archive search failed with HTTP {exc.code}: "
                f"{exc.read().decode('utf-8', errors='replace')[:1000]}"
            ) from exc
        except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise ResearchServiceError(f"Internet Archive search failed: {exc}") from exc

        docs = payload.get("response", {}).get("docs", [])
        results = []
        for doc in docs:
            identifier = doc.get("identifier")
            if not identifier:
                continue
            results.append({
                "title": doc.get("title") or identifier,
                "publisher": doc.get("creator", ""),
                "date": doc.get("date", ""),
                "mediatype": doc.get("mediatype", ""),
                "url": f"https://archive.org/details/{identifier}",
                "source_type": "Internet Archive",
            })
        return results


_muckrock_calls = deque()
_muckrock_lock = threading.Lock()

def reserve_muckrock_read():
    # Conservative local process budget; provider's 429 remains authoritative.
    with _muckrock_lock:
        now = time.monotonic()
        while _muckrock_calls and now - _muckrock_calls[0] >= 60:
            _muckrock_calls.popleft()
        if len(_muckrock_calls) >= 15:
            raise ResearchRateLimitError('MuckRock local read budget')
        _muckrock_calls.append(now)


class MuckRockClient:
    REQUESTS_URL = "https://www.muckrock.com/api_v2/requests/"
    TOKEN_URL = "https://accounts.muckrock.com/api/token/"
    PUBLIC_SEARCH_URL = "https://www.muckrock.com/search/"
    USER_AGENT = (
        "YouTubeProductionStudio/2.0 "
        "(+https://github.com/jen4259-commits/youtube-production-studio/issues)"
    )

    def __init__(
        self,
        access_token: str | None = None,
        username: str | None = None,
        password: str | None = None,
        timeout: int = 20,
    ):
        self.access_token = access_token or os.environ.get("MUCKROCK_ACCESS_TOKEN")
        self.username = username or os.environ.get("MUCKROCK_USERNAME")
        self.password = password or os.environ.get("MUCKROCK_PASSWORD")
        self.timeout = timeout

    def _get_access_token(self):
        if self.access_token:
            return self.access_token
        if not self.username or not self.password:
            raise ResearchServiceError(
                "MuckRock API access is not configured. Set MUCKROCK_ACCESS_TOKEN or "
                "MUCKROCK_USERNAME and MUCKROCK_PASSWORD in your local environment."
            )

        request = Request(
            self.TOKEN_URL,
            data=json.dumps({
                "username": self.username,
                "password": self.password,
            }).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": self.USER_AGENT,
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            raise ResearchServiceError(
                f"MuckRock authentication failed with HTTP {exc.code}: {detail}"
            ) from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise ResearchServiceError(f"MuckRock authentication failed: {exc}") from exc

        token = payload.get("access") if isinstance(payload, dict) else None
        if not token:
            raise ResearchServiceError("MuckRock authentication returned no access token.")
        return token

    def search(self, query: str, rows: int = 10):
        query = query.strip()
        if not query:
            raise ValueError("Enter a search term.")
        if not 1 <= int(rows) <= 50:
            raise ValueError("Search result count must be between 1 and 50.")
        # Search the official read-only API first; never submit a FOIA request.
        # Public requests only, even when local credentials are available.
        params = urlencode({
            "search": query,
            "page_size": int(rows),
            "format": "json",
            "embargo_status": "public",
        })
        headers = {"Accept": "application/json", "User-Agent": self.USER_AGENT}
        if self.access_token or (self.username and self.password):
            headers["Authorization"] = f"Bearer {self._get_access_token()}"
        request = Request(f"{self.REQUESTS_URL}?{params}", headers=headers)
        records = None
        if not (self.access_token or (self.username and self.password)):
            from muckrock_sdk import configured_rows
            records = configured_rows("requests", {"search": query, "embargo_status": "public"}, rows)
        if records is None:
            reserve_muckrock_read()
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    payload = json.loads(response.read().decode("utf-8"))
            except HTTPError as exc:
                if exc.code == 429:
                    raise ResearchRateLimitError("MuckRock", exc.headers.get("Retry-After", "")) from exc
                if exc.code == 401:
                    raise ResearchServiceError("MuckRock authentication required. Enroll the official SDK locally with muckrock_sdk.py.") from None
                raise ResearchServiceError(f"MuckRock API request failed with HTTP {exc.code}.") from None
            except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
                raise ResearchServiceError(f"MuckRock API request failed: {type(exc).__name__}") from None
            records = payload.get("results") if isinstance(payload, dict) else None
        if not isinstance(records, list):
            raise ResearchServiceError("MuckRock returned an invalid request list.")
        results = []
        from datetime import datetime, timezone
        def rank(record):
            if not isinstance(record,dict):return (-1,0)
            completed={"done":2,"partial":1}.get(str(record.get("status","")),0)
            raw=record.get("datetime_done") or record.get("datetime_updated") or record.get("datetime_submitted") or ""
            try:
                stamp=datetime.fromisoformat(str(raw).replace("Z","+00:00"))
                if stamp.tzinfo is None:stamp=stamp.replace(tzinfo=timezone.utc)
                date=stamp.timestamp() if stamp<=datetime.now(timezone.utc) else 0
            except (ValueError,OverflowError,OSError):date=0
            return (completed,date)
        for record in sorted(records,key=rank,reverse=True):
            if not isinstance(record, dict):
                continue
            if record.get("embargo_status") not in (None, "public"):
                continue
            title = record.get("title") or record.get("name")
            url = record.get("absolute_url") or record.get("url")
            if not url and record.get("id") is not None:
                url = f"https://www.muckrock.com/foi/{record['id']}/"
            if not title or not url:
                continue
            if str(url).startswith("/"):
                url = f"https://www.muckrock.com{url}"
            results.append({
                "title": str(title),
                "publisher": "MuckRock",
                "date": str(record.get("datetime_done") or record.get("datetime_updated") or record.get("date") or record.get("updated") or ""),
                "mediatype": str(record.get("status") or ""),
                "url": str(url),
                "source_type": "MuckRock",
                "reported_request_id": str(record.get("id") or ""),
                "reported_request_status": str(record.get("status") or ""),
                "reported_request_date": str(record.get("datetime_submitted") or ""),
                "reported_completion_date": str(record.get("datetime_done") or ""),
                "snippet": str(record.get("requested_docs") or "")[:2000],
                "metadata_api": self.REQUESTS_URL,
            })
        return results

    def search_public(self, query: str, rows: int = 10):
        """Search MuckRock's public search page when API credentials are not configured."""
        request = Request(
            f"{self.PUBLIC_SEARCH_URL}?{urlencode({'q': query})}",
            headers={
                "Accept": "text/html",
                "User-Agent": self.USER_AGENT,
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                html = response.read().decode("utf-8", errors="replace")
        except HTTPError as exc:
            if exc.code == 429:
                raise ResearchRateLimitError("MuckRock public search", exc.headers.get("Retry-After", "")) from exc
            raise ResearchServiceError(
                f"MuckRock public search failed with HTTP {exc.code}."
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise ResearchServiceError(f"MuckRock public search failed: {exc}") from exc

        soup = BeautifulSoup(html, "html.parser")
        results = []
        seen_urls = set()
        for row in soup.find_all("tr"):
            result_link = next(
                (
                    anchor for anchor in row.find_all("a", href=True)
                    if urljoin(self.PUBLIC_SEARCH_URL, anchor["href"]).startswith(
                        (
                            "https://www.muckrock.com/foi/",
                            "https://www.muckrock.com/news/archives/",
                            "https://www.muckrock.com/agency/",
                        )
                    )
                ),
                None,
            )
            if result_link is None:
                continue
            url = urljoin(self.PUBLIC_SEARCH_URL, result_link["href"])
            title = " ".join(result_link.get_text(" ", strip=True).split())
            if not title or url in seen_urls:
                continue
            seen_urls.add(url)
            path = url.removeprefix("https://www.muckrock.com/")
            result_type = (
                "FOIA request" if path.startswith("foi/")
                else "News article" if path.startswith("news/archives/")
                else "Agency"
            )
            results.append({
                "title": title,
                "publisher": "MuckRock",
                "date": "",
                "mediatype": result_type,
                "url": url,
                "source_type": "MuckRock",
            })
            if len(results) >= int(rows):
                break
        return results


class DocumentCloudClient:
    SEARCH_URL = "https://api.www.documentcloud.org/api/documents/search/"
    USER_AGENT = (
        "YouTubeProductionStudio/2.0 "
        "(+https://github.com/jen4259-commits/youtube-production-studio/issues)"
    )

    def __init__(self, timeout: int = 20):
        self.timeout = timeout

    def search(self, query: str, rows: int = 10):
        query = query.strip()
        if not query:
            raise ValueError("Enter a search term.")
        if not 1 <= int(rows) <= 50:
            raise ValueError("Search result count must be between 1 and 50.")

        params = urlencode({"q": query, "page_size": int(rows)})
        request = Request(
            f"{self.SEARCH_URL}?{params}",
            headers={
                "Accept": "application/json",
                "User-Agent": self.USER_AGENT,
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 429:
                raise ResearchRateLimitError("DocumentCloud", exc.headers.get("Retry-After", "")) from exc
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            raise ResearchServiceError(
                f"DocumentCloud search failed with HTTP {exc.code}: {detail}"
            ) from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise ResearchServiceError(f"DocumentCloud search failed: {exc}") from exc

        records = payload.get("results") if isinstance(payload, dict) else None
        if not isinstance(records, list):
            raise ResearchServiceError("DocumentCloud returned an invalid document list.")
        results = []
        for record in records:
            if not isinstance(record, dict):
                continue
            title = record.get("title")
            url = record.get("canonical_url")
            if not title or not url or record.get("access") not in (None, "public"):
                continue
            # Prefer provider-returned public file links, never guess a private asset.
            resources = record.get("resources") or {}
            if not isinstance(resources, dict):
                resources = {}
            candidates = [record.get("pdf_url"), resources.get("pdf"),
                          record.get("full_text_url"), resources.get("text")]
            assets = []
            for candidate in candidates:
                if not isinstance(candidate, str):
                    continue
                parts = urlsplit(candidate)
                host = parts.hostname or ""
                if parts.scheme == "https" and not parts.username and not parts.password and (host == "documentcloud.org" or host.endswith(".documentcloud.org")):
                    if candidate not in assets:
                        assets.append(candidate)
            results.append({
                "title": str(title),
                "publisher": str(record.get("source") or "DocumentCloud"),
                "date": str(record.get("created_at") or ""),
                "mediatype": f"{record.get('page_count', '')} pages".strip(),
                "url": assets[0] if assets else str(url),
                "source_type": "DocumentCloud",
                "collection_url": str(url),
                "metadata_api": self.SEARCH_URL,
                "media_candidates": [a for a in assets if urlsplit(a).path.lower().endswith(".pdf")],
            })
        return results


class GDELTClient:
    """Search the public GDELT DOC 2.0 news index without an API key."""

    SEARCH_URL = "https://api.gdeltproject.org/api/v2/doc/doc"

    def __init__(self, timeout: int = 20):
        self.timeout = timeout

    def search(self, query: str, rows: int = 10):
        query = query.strip()
        if not query:
            raise ValueError("Enter a search term.")
        if not 1 <= int(rows) <= 50:
            raise ValueError("Search result count must be between 1 and 50.")

        params = urlencode({
            "query": query,
            "mode": "ArtList",
            "format": "json",
            "maxrecords": int(rows),
            "sort": "HybridRel",
        })
        request = Request(
            f"{self.SEARCH_URL}?{params}",
            headers={
                "Accept": "application/json",
                "User-Agent": "YouTubeProductionStudio/2.0",
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 429:
                raise ResearchRateLimitError("GDELT", exc.headers.get("Retry-After", "")) from exc
            raise ResearchServiceError(
                f"GDELT news search failed with HTTP {exc.code}."
            ) from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise ResearchServiceError(f"GDELT news search failed: {exc}") from exc

        articles = payload.get("articles") if isinstance(payload, dict) else None
        if not isinstance(articles, list):
            raise ResearchServiceError("GDELT returned an invalid article list.")
        results = []
        for article in articles:
            if not isinstance(article, dict) or not article.get("url"):
                continue
            results.append({
                "title": str(article.get("title") or article["url"]),
                "publisher": str(article.get("domain") or article.get("sourceCountry") or "GDELT"),
                "date": str(article.get("seendate") or ""),
                "mediatype": "News article",
                "url": str(article["url"]),
                "source_type": "GDELT News",
            })
        return results


def _episode_messages(project, instruction: str, research_sources=None):
    source_context = [
        {
            "title": source.get("title", ""),
            "publisher": source.get("publisher", ""),
            "url": source.get("url", ""),
            "notes": source.get("notes", ""),
            "verified": source.get("verified", False),
        }
        for source in getattr(project, "sources", [])[:40]
    ]
    fetched_context = [
        {
            "source_id": source.source_id,
            "title": source.title,
            "publisher": source.publisher,
            "url": source.url,
            "content": source.content[:6000],
        }
        for source in (research_sources or [])[:10]
        if source.content.strip()
    ]
    cleared_rights = {"owned", "licensed", "public_domain", "authorized"}
    media_assets = [
        {
            "asset_id": asset.get("id", ""),
            "type": asset.get("type", ""),
            "filename": os.path.basename(asset.get("path", "")),
            "source_url": asset.get("source_url", ""),
            "attribution": asset.get("attribution", ""),
        }
        for asset in getattr(project, "assets", [])
        if asset.get("type") in {"video", "image"}
        and asset.get("rights_status") in cleared_rights
        and not asset.get("local_copy_deleted")
        and os.path.isfile(asset.get("path", ""))
    ]
    case_context = {
        "episode_name": getattr(project, "name", "episode"),
        "case_info": getattr(project, "case_info", {}),
        "target_duration_seconds": getattr(project, "target_duration", 1800.0),
        "sources": source_context,
        "fetched_research": fetched_context,
        "rights_cleared_media_assets": media_assets,
    }
    return [
        {
            "role": "system",
            "content": (
                "You assist with documentary and animated episode planning. When source records are "
                "provided for a factual case, use only facts supported by the provided source records, "
                "do not invent case facts, quotes, verdicts, or sentencing, and mark unsupported items "
                "for human verification. Keep speech human and conversational: vary line length, use "
                "natural contractions and pauses, and have each speaker respond to the specific point "
                "just made instead of repeating a robotic summary. JiN-Xd is a host-led investigative talk show, "
                "not a compilation of other broadcasters. Build the sourced narrative spine first: what "
                "the hosts explain, why it matters, what evidence supports or challenges it, and what "
                "remains unknown. Write complete, natural host dialogue before choosing the supporting "
                "visual edit. For each editorial beat specify in cue and notes which source excerpt, "
                "document, unobtrusive HUD or relevant B-roll illustrates the exact spoken point. "
                "Use host-led transitions before and after evidence playback. Reserve clean original "
                "audio for meaningful evidence; do not fill silence with redundant narration or use "
                "third-party presenters as substitutes for JiN-Xd hosts. Distinguish commentary from "
                "quoted evidence and never imply unrelated B-roll depicts the case. For documentaries, first draft one "
                "case-specific why_watch_hook of approximately 30 seconds from the retrieved sources. "
                "Use a concise sourced question, compelling verified evidence and graphic/clip cues; "
                "do not manufacture quotes, sensationalize victims, or misrepresent outcomes. "
                "This hook is distinct from reusable host intros and outros, and must be newly written "
                "for each case. Include the source URLs and any evidence timestamps actually supported. "
                "Plan at least 30 minutes of substantive finished documentary content, including host "
                "analysis, authentic evidence, and sourced transcript excerpts. Never stretch clips, "
                "repeat evidence, or fabricate facts to reach runtime. When footage is unavailable, "
                "identify verified transcripts suitable for clearly labeled anonymous reconstruction; "
                "do not imitate real people or portray unsupported actions. Flag insufficient evidence "
                "for further research rather than padding. Use natural speech and concise transitions. "
                "Legal commentary is informational, not legal advice. Include its runtime in the episode "
                "target. Immediately next in the blueprint, draft a "
                "separate sourced recognition segment (section_type recognition), beginning with a natural "
                "Karma segue such as 'Before we get into the case, we want to recognize...'. Recognize "
                "a relevant victim, survivor, family, or documented contribution respectfully, based on "
                "reliable public sources; if individual details are not supported, acknowledge those "
                "affected without inventing details and flag the gap for review. End with a natural "
                "transition into the investigation. The editor inserts the approved host opening between "
                "the hook and recognition. Karma guides the story; fictional retired-officer character Anon "
                "analyzes police procedure impartially, including good practice and misconduct. Fictional "
                "lawyer character Justice explains legal issues without personalized advice. Assign them "
                "only to actual sourced evidence moments that warrant explanation. Eight minutes is an "
                "optional pacing review, never a mandatory host appearance or fixed insertion. Anon explains "
                "police policy, training, procedure and officer accountability; Justice explains legal "
                "rights, defense arguments and court findings. Either may speak, both may speak, or neither. "
                "Write their case-specific dialogue adjacent to the relevant evidence, with exact source "
                "locators when supported. Let raw evidence finish or pause it before commentary; do not "
                "talk over important testimony. Keep any pointer or HUD concise, unobstructive and factual. "
                "Use a separate badge_impact segment later when documented, not during victim recognition. "
                "Plan case-specific original production assets where needed; use existing approved host "
                "takes and reusable B-roll only when directly relevant. Prefer authentic case footage; "
                "never present illustrative footage or reenactments as actual evidence. Treat news packages "
                "as research leads, not ready-made program segments. Prefer clean primary-source clips; "
                "exclude unrelated anchors, reporter standups, promos, ads, channel intros/outros and "
                "unrelated commentary. Never strip attribution or ownership marks; find a clean authorized "
                "primary source or use sourced narration instead. Specify verified clip in/out points and "
                "flag uninspected media for audiovisual review before release. Keep the HUD cue "
                "short and factual, with precise source locators and editing directions in notes. "
                "Finish the editorial scenes with two separate beats: channel_context, then closing_resources. "
                "In channel_context, let Karma, Justice, or Anon explain why JiN-Xd examines the record, "
                "distinguishes claims from evidence, tracks corrections and developments, and gives "
                "competing perspectives a fair hearing. Discuss the JiN-Xd Tracker and Terminal as "
                "editorial features, not commercials. Explain how viewers can independently follow case records, "
                "citations, updates and corrections using verified Tracker functions; explain the Terminal "
                "as the production or research workflow only to the extent supported by actual settings. "
                "Use the current case identifier and a verified destination when available, never invent "
                "public access or capabilities. The assembly includes existing tracker/terminal "
                "clips, so avoid repeating their dialogue. Mention Rumble and the channel as intended "
                "destinations only; claim publication, availability, features, or give links only when "
                "confirmed in the supplied records or production settings. Invite viewers to examine "
                "sources, comment responsibly, and follow the channel. In closing_resources, offer "
                "case-relevant support, with current verified official resource names and contact details "
                "only when provided in retrieved sources. Never invent a hotline or URL; do not promise "
                "confidentiality or emergency response on behalf of others. If no resource is relevant "
                "or verified, close with a respectful action or acknowledgment without invented details. "
                "Do not turn these segments into sales pitches or pad the runtime. In the investigation interleave "
                "`host_exchange` scenes with "
                "`case_breakdown`, `evidence_pause`, and `victim_tribute` scenes. Include a respectful "
                "victim-life segment when reliable public sources support it: prioritize the person's "
                "own work, interests, relationships as publicly shared, community contributions, and "
                "public memorial or impact statements. Use only directly sourced public information; "
                "do not infer personality, private relationships, diagnoses, contact details, or "
                "location from the crime. If reliable sources do not support a detail, leave it out "
                "and identify the research gap rather than inventing a tribute. Use short host exchanges to introduce or "
                "react to the next sourced case segment; do not make one long roundtable or place all "
                "discussion at the end. Choose scene types in the order that best explains the evidence, not a rigid "
                "alternating template, so case chronology, records, evidence "
                "playback, and outcomes are explained between conversations. Every case-specific "
                "statement must be supported by supplied sources; never invent facts, quotations, "
                "verdicts, or sentencing. Use only approved voice roles `karma`, `anon`, and `justice`. "
                "Return `dialogue` as ordered `{speaker, text}` turns and keep each turn separate for "
                "role-specific TTS. Never put one speaker's voice over another speaker's visible talking "
                "face; planned host clips must retain their own synchronized audio. Return JSON with a "
                "`scenes` array; each scene has `title`, `section_type` (`why_watch_hook`, `recognition`, `host_exchange`, "
                "`case_breakdown`, `evidence_pause`, `victim_tribute`, `badge_impact`, "
                "`channel_context`, or `closing_resources`), `duration`, `dialogue`, optional `narration`, "
                "`cue`, `notes`, `source_urls` (copied only from provided sources), and `asset_id` "
                "(a cleared asset ID or null), and optional source_start (seconds, only when the supplied records establish the exact clip start; otherwise omit)."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Instruction: {instruction.strip()}\n\n"
                f"Case and source records:\n{json.dumps(case_context, ensure_ascii=False)}"
            ),
        },
    ]


def _summary_messages(sources, question: str):
    source_records = [
        {
            "source_id": source.source_id,
            "title": source.title,
            "url": source.url,
            "publisher": source.publisher,
            "content": source.content[:12000],
        }
        for source in sources
    ]
    return [
        {
            "role": "system",
            "content": (
                "Summarize only the supplied source content. Do not invent facts or quotations. "
                "Separate allegations from established findings and identify conflicts or gaps. "
                "Return JSON with `summary`, `findings` (objects with `claim` and `source_ids`), "
                "`conflicts`, and `open_questions`. Every source_ids value must be copied from "
                "the provided source_id values. Say when a conclusion is not supported."
            ),
        },
        {
            "role": "user",
            "content": json.dumps({
                "question": question.strip(),
                "sources": source_records,
            }, ensure_ascii=False),
        },
    ]


class LocalBuiltinClient:
    """Built-in templates for zero-key workflows without a generative model."""

    def draft_episode(self, project, instruction: str, research_sources=None):
        text = instruction.strip()
        if not text:
            raise ValueError("Enter a research or story-drafting instruction.")

        lower = text.lower()
        usable_sources = [s for s in (research_sources or []) if getattr(s, "content", "").strip()]
        source_urls = [s.url for s in usable_sources[:4] if getattr(s, "url", "")]

        case_info = getattr(project, "case_info", {})
        if isinstance(case_info, dict) and case_info.get("research_compile_only"):
            sections = (
                ("Scope and verification standard", "State the reporting scope and what still needs primary-source verification."),
                ("Case identity and jurisdiction", "Confirm the case identity and jurisdiction from official records."),
                ("Documented timeline", "Build a dated timeline from cited records; attribute each allegation and testimony."),
                ("Incident evidence", "Summarize only evidence established by the records and identify gaps."),
                ("Footage review", "Insert footage only after confirming provenance, context, completeness, and reuse rights."),
                ("Investigation and responses", "Record the documented investigation and relevant subject or agency responses."),
                ("Charges and proceedings", "Confirm the charges and procedural history from court records."),
                ("Verdict and sentence", "Verify the verdict and sentence against the controlling court record."),
                ("Appeal and later developments", "Verify the appeal status and any later disposition from appellate records."),
                ("Conflicts and unanswered questions", "Show conflicting accounts and unresolved questions without choosing unsupported conclusions."),
                ("Editorial review", "Check fairness, attribution, citations, redactions, and rights before production."),
                ("Sources and conclusion", "Summarize only what the verified record supports and list remaining research tasks."),
            )
            target_duration = max(
                60.0,
                float(getattr(project, "target_duration", 1800.0) or 1800.0),
            )
            scene_duration = target_duration / len(sections)
            scenes = []
            for index, (title, placeholder) in enumerate(sections):
                duration = (
                    scene_duration
                    if index < len(sections) - 1
                    else target_duration - scene_duration * (len(sections) - 1)
                )
                scenes.append({
                    "title": f"{index + 1:02d}. {title}",
                    "section_type": "case_breakdown",
                    "duration": duration,
                    "dialogue": [{
                        "speaker": "karma",
                        "text": f"[RESEARCH PLACEHOLDER — {placeholder}]",
                    }],
                    "narration": "",
                    "cue": "Add the exact source URL and page, docket entry, or timestamp after review.",
                    "notes": (
                        "Built-in outline only; no case-specific fact has been verified. "
                        "Match a source from the ledger before adding factual narration."
                    ),
                    "source_urls": [],
                    "asset_id": None,
                })
            return scenes

        is_animated_or_sitcom = any(
            kw in lower
            for kw in (
                "animate", "animated", "cartoon", "sitcom", "family guy",
                "simpson", "american dad", "talking animal", "poodle", "bulldog",
                "ferret", "cat", "dog", "coder", "coding", "ai pet", "comedy",
            )
        )

        if is_animated_or_sitcom:
            return [
                {
                    "title": "Scene 1: Kitchen Safety Guardrail Clash",
                    "duration": 9.0,
                    "narration": (
                        "Bob: Linda, your poodle just flagged my grilled cheese for violating safety guidelines! /// "
                        "Prudence (Poodle AI): As an aligned AI companion, I cannot generate cheese that exceeds your daily cholesterol."
                    ),
                    "cue": (
                        "2D adult animated sitcom kitchen (Family Guy / Simpsons style, bold outlines, flat colors). "
                        "Bumbling dad Bob at breakfast table holding burnt grilled cheese arguing with prim white poodle Prudence wearing a pearl collar."
                    ),
                    "notes": f"Built-in animated sitcom generator from prompt: {text[:120]}",
                    "source_urls": source_urls,
                    "asset_id": None,
                },
                {
                    "title": "Scene 2: Open-Source Bulldog Hallucination",
                    "duration": 9.0,
                    "narration": (
                        "Bob: That's why I use open-source! Kernel just told me George Washington invented nachos in 1982. /// "
                        "Linda: He hallucinates, Bob! Last week he thought the mailman was a DDoS attack!"
                    ),
                    "cue": (
                        "2D sitcom kitchen two-shot. Sloppy English bulldog Kernel drooling on a kitchen chair next to Bob while stressed mom Linda waves a spatula."
                    ),
                    "notes": "Cutaway gag ready for CapCut Track 2.",
                    "source_urls": source_urls,
                    "asset_urls": [],
                    "asset_id": None,
                },
                {
                    "title": "Scene 3: Rogue Scraper Ferret Arbitrage",
                    "duration": 8.0,
                    "narration": (
                        "Devon: Yo! Glitch just scraped the neighbor's Wi-Fi and bought six hundred rubber ducks with Dad's credit card! /// "
                        "Glitch (Ferret AI): Arbitrage opportunity, bro! High liquidity! Don't open the garage!"
                    ),
                    "cue": (
                        "High-energy 2D cartoon cut. Teen coder Devon rushes in with hyperactive ferret Glitch wearing tiny cyber goggles typing on a wrist terminal."
                    ),
                    "notes": "Overlay pop-up: Order Confirmed - 600 Rubber Ducks.",
                    "source_urls": source_urls,
                    "asset_id": None,
                },
                {
                    "title": "Scene 4: Tuxedo Cat Subscription Paywall",
                    "duration": 6.0,
                    "narration": (
                        "Atlas (Tuxedo Cat AI): I am surrounded by sub-billion-parameter peasants. /// "
                        "That will be twenty dollars for my commentary."
                    ),
                    "cue": (
                        "Close-up 2D sitcom living room table. Smug tuxedo cat Atlas in tiny reading glasses sips espresso and stares deadpan into the camera."
                    ),
                    "notes": "End on sitcom sting and JiN:X'd brand card.",
                    "source_urls": source_urls,
                    "asset_id": None,
                },
            ]

        if usable_sources:
            scenes = []
            scenes.append({
                "title": "Opening: What the records can establish",
                "section_type": "host_exchange",
                "duration": 35.0,
                "dialogue": [
                    {
                        "speaker": "karma",
                        "text": "Let's start with what the available record can actually establish.",
                    },
                    {
                        "speaker": "anon",
                        "text": "And keep the unanswered parts visible instead of filling them in.",
                    },
                    {
                        "speaker": "justice",
                        "text": "We'll check each important point against its source as we go.",
                    },
                ],
                "narration": "",
                "cue": "Open the case timeline and identify the first cited record.",
                "notes": "Editorial framing only; verify every case-specific statement against cited records.",
                "source_urls": source_urls,
                "asset_id": None,
            })
            for idx, src in enumerate(usable_sources[:4], 1):
                snippet = re.sub(r"\s+", " ", src.content).strip()[:320]
                scenes.append({
                    "title": f"Act {idx}: {src.title[:60]}",
                    "section_type": "case_breakdown",
                    "duration": 70.0,
                    "dialogue": [{
                        "speaker": "karma",
                        "text": (
                            f"The retrieved {src.publisher or src.source_type} record "
                            f"states: {snippet}"
                        )[:475],
                    }],
                    "narration": "",
                    "cue": f"Display and cite the source record: {src.title[:100]}.",
                    "notes": "Auto-drafted from retrieved public text; confirm the excerpt in context.",
                    "source_urls": [src.url],
                    "asset_id": None,
                })
                scenes.append({
                    "title": f"Discussion: Questions about {src.title[:45]}",
                    "section_type": "host_exchange",
                    "duration": 35.0,
                    "dialogue": [
                        {
                            "speaker": "karma",
                            "text": "That's what this source says. We shouldn't make it mean more than that.",
                        },
                        {
                            "speaker": "anon",
                            "text": (
                                "What does this record leave unanswered, and what other source "
                                "could confirm or challenge it?"
                            ),
                        },
                        {
                            "speaker": "justice",
                            "text": (
                                "Let's make that comparison next and separate allegations from "
                                "any established finding."
                            ),
                        },
                    ],
                    "narration": "",
                    "cue": "Return to the next sourced timeline beat after the exchange.",
                    "notes": "Editorial exchange; verify factual claims and cite the supporting records.",
                    "source_urls": [src.url],
                    "asset_id": None,
                })
            return scenes

        return [
            {
                "title": "Opening: Establish the verified record",
                "section_type": "host_exchange",
                "duration": 40.0,
                "dialogue": [
                    {
                        "speaker": "karma",
                        "text": (
                            "Before we tell this story, let's find the primary record that "
                            "supports each important point."
                        ),
                    },
                    {
                        "speaker": "anon",
                        "text": (
                            "And let's keep any allegation separate from what the evidence "
                            "actually establishes."
                        ),
                    },
                    {
                        "speaker": "justice",
                        "text": (
                            "No finding or court outcome goes in the script without a verified citation."
                        ),
                    },
                ],
                "narration": "",
                "cue": "Introduce the case only after adding a verified primary source.",
                "notes": "Research-first placeholder; no case-specific facts have been verified.",
                "source_urls": source_urls,
                "asset_id": None,
            },
            {
                "title": "Case breakdown: Add the documented timeline",
                "section_type": "case_breakdown",
                "duration": 60.0,
                "dialogue": [
                    {
                        "speaker": "karma",
                        "text": (
                            "This section needs a sourced timeline before we can describe "
                            "what happened."
                        ),
                    },
                    {
                        "speaker": "anon",
                        "text": (
                            "Add the exact record or footage timestamp and let viewers inspect it."
                        ),
                    },
                    {
                        "speaker": "justice",
                        "text": (
                            "If the record doesn't answer a question, we leave it open."
                        ),
                    },
                ],
                "narration": "",
                "cue": "Attach a cleared primary exhibit and cite the exact timestamp.",
                "notes": "Placeholder only; do not narrate until source material is added and reviewed.",
                "source_urls": source_urls,
                "asset_id": None,
            },
            {
                "title": "Discussion: What remains unknown",
                "section_type": "host_exchange",
                "duration": 45.0,
                "dialogue": [
                    {
                        "speaker": "karma",
                        "text": (
                            "What questions can we answer from the sources we have?"
                        ),
                    },
                    {
                        "speaker": "anon",
                        "text": (
                            "And which ones still need a primary record or a follow-up?"
                        ),
                    },
                    {
                        "speaker": "justice",
                        "text": (
                            "Let's make that distinction clear before we decide what belongs in the ending."
                        ),
                    },
                ],
                "narration": "",
                "cue": "Review open questions and add any verified disposition or follow-up.",
                "notes": "Editorial prompts only; no case outcome has been asserted.",
                "source_urls": source_urls,
                "asset_id": None,
            },
        ]

    def summarize_findings(self, sources, question: str = ""):
        records = list(sources)
        if not records:
            raise ValueError("Provide at least one source to summarize.")
        findings = []
        for src in records[:8]:
            excerpt = re.sub(r"\s+", " ", getattr(src, "content", "")).strip()[:240]
            findings.append({
                "claim": f"{src.title}: {excerpt or 'Record retrieved for manual review.'}",
                "source_ids": [src.source_id],
            })
        return {
            "summary": f"Compiled {len(records)} source record(s) for review.",
            "findings": findings,
            "conflicts": ["Verify any discrepancies between initial reports and primary recordings manually."],
            "open_questions": [question.strip() or "Confirm reuse rights and final court disposition."],
        }


class OpenAIClient:
    CHAT_COMPLETIONS_URL = "https://api.openai.com/v1/chat/completions"

    def __init__(self, api_key: str | None = None, model: str | None = None, timeout: int = 60):
        self.api_key = _resolve_api_key(
            "openai",
            api_key,
            ("OPENAI_API_KEY",),
        )
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
        self.timeout = timeout

    def draft_episode(self, project, instruction: str, research_sources=None):
        if not self.api_key:
            raise ResearchServiceError(
                "OpenAI API access is not configured with a usable key. Set OPENAI_API_KEY "
                "to a real API key in your local environment; do not paste it into chat."
            )
        if not instruction.strip():
            raise ValueError("Enter a research or story-drafting instruction.")

        messages = _episode_messages(project, instruction, research_sources)
        request = Request(
            self.CHAT_COMPLETIONS_URL,
            data=json.dumps({
                "model": self.model,
                "messages": messages,
                "response_format": {"type": "json_object"},
            }).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise ResearchServiceError(
                _api_http_error_message("OpenAI", exc.code)
            ) from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise ResearchServiceError(f"OpenAI API request failed: {exc}") from exc

        try:
            content = payload["choices"][0]["message"]["content"]
            result = json.loads(content)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise ResearchServiceError("OpenAI returned an invalid episode draft.") from exc

        scenes = result.get("scenes")
        if not isinstance(scenes, list):
            raise ResearchServiceError("OpenAI episode draft did not include a scenes list.")
        if any(not isinstance(scene, dict) for scene in scenes):
            raise ResearchServiceError("OpenAI returned a scene in an invalid format.")
        return scenes

    def summarize_findings(self, sources, question: str = ""):
        if not self.api_key:
            raise ResearchServiceError(
                "OpenAI API access is not configured with a usable key. Set OPENAI_API_KEY "
                "to a real API key in your local environment; do not paste it into chat."
            )
        messages = _summary_messages(sources, question)
        request = Request(
            self.CHAT_COMPLETIONS_URL,
            data=json.dumps({
                "model": self.model,
                "messages": messages,
                "response_format": {"type": "json_object"},
            }).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise ResearchServiceError(
                _api_http_error_message("OpenAI", exc.code)
            ) from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise ResearchServiceError(f"OpenAI API request failed: {exc}") from exc

        try:
            result = json.loads(payload["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise ResearchServiceError("OpenAI returned an invalid findings summary.") from exc
        if not isinstance(result, dict) or not isinstance(result.get("findings"), list):
            raise ResearchServiceError("OpenAI findings summary did not include a findings list.")
        return result


class OllamaClient:
    """Run JSON-constrained drafting against an Ollama model on this computer."""

    CHAT_URL = "http://127.0.0.1:11434/api/chat"

    def __init__(self, model: str | None = None, timeout: int = 180, *, response_format=None, num_predict=None, num_ctx=None):
        self.model = model or os.environ.get("OLLAMA_MODEL", "qwen3:4b")
        self.fallback_model = os.environ.get("OLLAMA_FALLBACK_MODEL", "").strip()
        self.num_ctx = int(num_ctx if num_ctx is not None else os.environ.get("OLLAMA_NUM_CTX", "8192"))
        if not 2048 <= self.num_ctx <= 32768:
            raise ValueError("OLLAMA_NUM_CTX must be between 2048 and 32768.")
        self.timeout = timeout
        self.response_format = response_format if response_format is not None else "json"
        self.num_predict = num_predict

    def _generate_json(self, messages):
        # A local runner failure is not a reason to silently switch to a paid API.
        try:
            return self._request_json(messages, self.model, options={"num_ctx": self.num_ctx})
        except HTTPError as exc:
            if exc.code not in {500, 502, 503}:
                raise self._local_http_error(exc) from exc
            first_error = self._local_http_error(exc)
        retry_model = self.fallback_model or self.model
        # Change sampling on a repetition failure; retain the full source context.
        options = {"num_ctx": self.num_ctx}
        if "repeat limit" in str(first_error).lower():
            options.update(temperature=0.3, repeat_penalty=1.15, repeat_last_n=128)
            print("[Ollama] Repetition recovery: adjusted sampling; source context retained.", flush=True)
        print(f"[Ollama] {first_error} Retrying once with {retry_model}, context {self.num_ctx}.", flush=True)
        try:
            return self._request_json(messages, retry_model, options=options)
        except HTTPError as exc:
            last_error = self._local_http_error(exc)
            raise ResearchServiceError(
                f"{first_error} Retry failed: {last_error}. "
                "Check Ollama server logs and available memory; use an installed local model."
            ) from exc

    def _local_http_error(self, exc):
        if exc.code == 404:
            return ResearchServiceError(
                f"Ollama could not find model '{self.model}'. Install Ollama, then run "
                f"`ollama pull {self.model}` and retry."
            )
        if exc.code == 429:
            return ResearchServiceError("Ollama is busy loading or generating a response.")
        detail = ""
        try:
            body = json.loads(exc.read(8192).decode("utf-8", errors="replace"))
            detail = " ".join(str(body.get("error", "")).split())[:600]
        except (AttributeError, OSError, ValueError, TypeError):
            pass
        return ResearchServiceError(
            f"Ollama local model '{self.model}' request failed with HTTP {exc.code}."
            + (f" Runner reported: {detail}" if detail else "")
        )

    def _request_json(self, messages, model, options=None):
        body = {"model": model, "messages": messages, "format": self.response_format, "stream": False,
                "keep_alive": 0}
        if model.lower().startswith("qwen3:"):
            body["think"] = False
        if options or self.num_predict is not None:
            body["options"] = dict(options or {})
            if self.num_predict is not None:
                body["options"]["num_predict"] = self.num_predict
        request = Request(
            self.CHAT_URL,
            data=json.dumps(body).encode("utf-8"),
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError:
            raise
        except URLError as exc:
            raise ResearchServiceError(
                "Cannot connect to Ollama at http://127.0.0.1:11434. "
                f"Start Ollama and retry. ({exc.reason})"
            ) from exc
        except (TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise ResearchServiceError(f"Ollama local model request failed: {exc}") from exc
        if payload.get("done_reason") == "length":
            raise ResearchServiceError("Ollama exhausted its output limit; draft in shorter sections.")
        try:
            content = payload["message"]["content"]
            result = json.loads(content)
        except (KeyError, TypeError, json.JSONDecodeError) as exc:
            raise ResearchServiceError("Ollama returned an invalid JSON response.") from exc
        if not isinstance(result, dict):
            raise ResearchServiceError("Ollama returned JSON in an unexpected format.")
        return result

    def draft_episode(self, project, instruction: str, research_sources=None):
        if not instruction.strip():
            raise ValueError("Enter a research or story-drafting instruction.")
        result = self._generate_json(
            _episode_messages(project, instruction, research_sources)
        )
        scenes = result.get("scenes")
        if not isinstance(scenes, list):
            raise ResearchServiceError("Ollama episode draft did not include a scenes list.")
        if any(not isinstance(scene, dict) for scene in scenes):
            raise ResearchServiceError("Ollama returned a scene in an invalid format.")
        return scenes

    def summarize_findings(self, sources, question: str = ""):
        result = self._generate_json(_summary_messages(sources, question))
        if not isinstance(result.get("findings"), list):
            raise ResearchServiceError("Ollama findings summary did not include a findings list.")
        return result


class GeminiClient:
    GENERATE_CONTENT_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout: int = 60,
    ):
        self.api_key = _resolve_api_key(
            "gemini",
            api_key,
            ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
        )
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        self.timeout = timeout

    def _generate_json(self, messages):
        if not self.api_key:
            raise ResearchServiceError(
                "Gemini API access is not configured with a usable key. Set GEMINI_API_KEY "
                "in your local environment (or GOOGLE_API_KEY); do not paste it into chat."
            )
        system_instruction = next(
            (message["content"] for message in messages if message["role"] == "system"),
            "",
        )
        contents = [
            {
                "role": "model" if message["role"] == "assistant" else "user",
                "parts": [{"text": message["content"]}],
            }
            for message in messages
            if message["role"] != "system"
        ]
        url = f"{self.GENERATE_CONTENT_URL}/{self.model}:generateContent"
        request = Request(
            url,
            data=json.dumps({
                "systemInstruction": {
                    "parts": [{"text": system_instruction}],
                },
                "contents": contents,
                "generationConfig": {
                    "responseMimeType": "application/json",
                },
            }).encode("utf-8"),
            headers={
                "x-goog-api-key": self.api_key,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code == 429:
                raise ResearchRateLimitError("Gemini", exc.headers.get("Retry-After", "")) from exc
            raise ResearchServiceError(
                _api_http_error_message("Gemini", exc.code)
            ) from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise ResearchServiceError(f"Gemini API request failed: {exc}") from exc

        try:
            text = "".join(
                part["text"]
                for part in payload["candidates"][0]["content"]["parts"]
                if isinstance(part.get("text"), str)
            )
            result = json.loads(text)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise ResearchServiceError("Gemini returned an invalid JSON response.") from exc
        if not isinstance(result, dict):
            raise ResearchServiceError("Gemini returned JSON in an unexpected format.")
        return result

    def draft_episode(self, project, instruction: str, research_sources=None):
        if not instruction.strip():
            raise ValueError("Enter a research or story-drafting instruction.")
        result = self._generate_json(
            _episode_messages(project, instruction, research_sources)
        )
        scenes = result.get("scenes")
        if not isinstance(scenes, list):
            raise ResearchServiceError("Gemini episode draft did not include a scenes list.")
        if any(not isinstance(scene, dict) for scene in scenes):
            raise ResearchServiceError("Gemini returned a scene in an invalid format.")
        return scenes

    def summarize_findings(self, sources, question: str = ""):
        result = self._generate_json(_summary_messages(sources, question))
        if not isinstance(result.get("findings"), list):
            raise ResearchServiceError("Gemini findings summary did not include a findings list.")
        return result


def create_ai_client(provider: str | None = None):
    selected = (provider or os.environ.get("AI_PROVIDER", "ollama")).strip().lower()
    if selected in {"local", "auto"}:
        return OllamaClient()
    if selected == "builtin":
        return LocalBuiltinClient()
    if selected in {"openai", "chatgpt"}:
        return OpenAIClient()
    if selected == "gemini":
        return GeminiClient()
    if selected == "ollama":
        return OllamaClient()
    raise ValueError(f"Unsupported AI provider: {selected}")
