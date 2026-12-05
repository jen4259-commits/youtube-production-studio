"""Read-only public archives, media metadata and dedicated collection indexes.

No paid APIs, account creation, secret storage, private archives or publication.
Returned license fields are source assertions, not clearance.
"""
from __future__ import annotations
import json
import os
import re
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit
from xml.etree import ElementTree
import requests
from bs4 import BeautifulSoup
from google_query import SearchQuery

AGENT="JiN-Xd Production Research/1.0 (+https://github.com/jen4259-commits/youtube-production-studio/issues)"
PORTALS=(
    ("Chicago COPA","https://www.chicagocopa.org/data-cases/case-portal/"),
    ("LAPD critical incident videos","https://www.lapdonline.org/office-of-the-chief-of-police/professional-standards-bureau/critical-incident-videos/"),
    ("NYPD video releases","https://www.nyc.gov/site/nypd/media/video-media-center/video-media-center-landing.page"),
)
VIDEO=(".mp4",".mov",".webm",".mkv",".m4v",".mpeg")
AUDIO=(".mp3",".wav",".m4a",".ogg",".flac",".aac")
DOCUMENT=(".pdf",)
IMAGE=(".jpg",".jpeg",".png",".webp")
LIMIT=4*1024*1024

def read_public(url,params=None,headers=None):
    """Bounded public GET. Validate each redirect; no credentials in URLs."""
    from source_research import SourceResearchEngine
    for _ in range(5):
        SourceResearchEngine._validate_public_url(url)
        with requests.get(url,params=params,headers={"User-Agent":AGENT,**(headers or {})},
                          stream=True,timeout=(5,15),allow_redirects=False) as response:
            if response.is_redirect or response.is_permanent_redirect:
                if headers and any(k.lower() in {"authorization","x-api-key"} for k in headers):
                    raise RuntimeError("Authenticated API redirect refused.")
                url=urljoin(url,response.headers["Location"]);params=None;continue
            response.raise_for_status()
            data=bytearray()
            for chunk in response.iter_content(65536):
                data.extend(chunk)
                if len(data)>LIMIT:raise ValueError("Collection response exceeds size limit.")
            return bytes(data)
    raise ValueError("Collection redirects exceeded limit.")

def read_json(url,params=None,headers=None):
    return json.loads(read_public(url,params,headers))

def as_text(value):
    if isinstance(value,list):return "; ".join(map(str,value))
    return str(value or "")

def plain(value):
    return BeautifulSoup(as_text(value),"html.parser").get_text(" ",strip=True)

def archive_media(query,rows):
    # Archive.org Lucene query; escape producer keywords, not a raw URL.
    phrase=re.sub(r'[\\"]',' ',query).strip()
    data=read_json("https://archive.org/advancedsearch.php",
        [("q",f'({phrase}) AND (mediatype:movies OR mediatype:audio OR mediatype:texts)'),
         ("fl[]","identifier"),("fl[]","title"),("rows",min(rows,8)),("output","json")])
    result=[]
    for row in data.get("response",{}).get("docs",[])[:rows]:
        ident=str(row.get("identifier",""))
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",ident):continue
        try: item=read_json("https://archive.org/metadata/"+quote(ident,safe=""))
        except Exception: continue
        meta=item.get("metadata",{})
        if str(meta.get("access-restricted-item","")).lower() in {"true","1","yes"} or item.get("is_dark"):continue
        media=[]; files=[]
        for f in item.get("files",[]):
            name=str(f.get("name","")); ext=Path(name).suffix.lower()
            if not name or str(f.get("private","")).lower() in {"true","1","yes"}:continue
            if ext not in VIDEO+AUDIO+DOCUMENT+IMAGE:continue
            if name.startswith("/") or ".." in name.split("/"):continue
            url="https://archive.org/download/"+quote(ident,safe="")+"/"+quote(name,safe="/")
            files.append({"url":url,"name":name,"size":f.get("size"),"format":f.get("format"),"source":f.get("source")})
            if ext in VIDEO+AUDIO+DOCUMENT:media.append(url)
            if len(files)>=24:break
        result.append({"title":as_text(meta.get("title") or row.get("title") or ident),
            "publisher":as_text(meta.get("creator") or "Internet Archive"),
            "date":as_text(meta.get("date")),"url":"https://archive.org/details/"+ident,
            "source_type":"Internet Archive media metadata","snippet":plain(meta.get("description"))[:2000],
            "collection_id":ident,"media_candidates":media,"archive_files":files,
            "reported_license":as_text(meta.get("licenseurl") or meta.get("rights")),
            "reported_creator":as_text(meta.get("creator")),"metadata_api":"https://archive.org/metadata/"+ident})
    return result

def commons(query,rows):
    data=read_json("https://commons.wikimedia.org/w/api.php",
        {"action":"query","format":"json","generator":"search","gsrsearch":query,
         "gsrnamespace":6,"gsrlimit":min(rows,20),"prop":"imageinfo",
         "iiprop":"url|mime|size|extmetadata"})
    result=[]
    for page in data.get("query",{}).get("pages",{}).values():
        info=(page.get("imageinfo") or [{}])[0]; url=info.get("descriptionurl"); media=info.get("url")
        if not url or not media:continue
        ext=info.get("extmetadata",{})
        value=lambda key:plain(ext.get(key,{}).get("value"))
        result.append({"title":page.get("title",url),"url":url,"publisher":value("Artist") or "Wikimedia Commons",
            "source_type":"Wikimedia Commons media","snippet":value("ImageDescription")[:1500],
            "media_candidates":[media],"reported_license":value("LicenseShortName"),
            "reported_license_url":value("LicenseUrl"),"reported_creator":value("Artist"),
            "reported_attribution":value("Credit"),"media_mime":info.get("mime"),"media_size":info.get("size")})
    return result[:rows]

def library_of_congress(query,rows):
    data=read_json("https://www.loc.gov/search/",{"q":query,"fo":"json","c":min(rows,20)})
    return [{"title":as_text(item.get("title")),"publisher":"Library of Congress",
             "url":item["url"] if item.get("url") else item["id"],
             "date":as_text(item.get("date")),"source_type":"Library of Congress",
             "snippet":plain(item.get("description"))[:1500]}
            for item in data.get("results",[])[:rows] if item.get("title") and (item.get("url") or item.get("id"))]

def collection_entries():
    # Producer can extend these entries with exact public RSS/Atom feeds and
    # official release indexes (e.g. verified auditor channel feeds).
    path=Path(os.getenv("JINXD_SOURCE_COLLECTIONS",str(Path(__file__).resolve().parent/"source_collections.json"))).expanduser()
    defaults=[{"name":name,"url":url,"kind":"portal"} for name,url in PORTALS]
    if path.is_file():
        config=json.loads(path.read_text(encoding="utf-8"))
        for item in config.get("collections",[])[:25]:
            if item.get("enabled",True) and item.get("kind") in {"portal","feed"} and item.get("url") and item.get("name"):
                defaults.append(item)
    return defaults

def collection_search(query,rows):
    rule=SearchQuery(query)
    results=[]; failures=[]
    from types import SimpleNamespace
    for entry in collection_entries():
        try:
            body=read_public(entry["url"])
            found=[]
            if entry["kind"]=="feed":
                root=ElementTree.fromstring(body)
                for element in root.findall(".//item")+root.findall(".//{http://www.w3.org/2005/Atom}entry"):
                    ns="{http://www.w3.org/2005/Atom}"
                    title=element.findtext("title") or element.findtext(ns+"title") or ""
                    link=element.findtext("link")
                    if not link:
                        a=element.find(ns+"link")
                        link=a.get("href") if a is not None else ""
                    date=element.findtext("pubDate") or element.findtext(ns+"published") or ""
                    if title and link:found.append((title,link,date))
            else:
                soup=BeautifulSoup(body,"html.parser")
                for a in soup.find_all("a",href=True):
                    title=" ".join(a.get_text(" ",strip=True).split())
                    href=urljoin(entry["url"],a["href"])
                    parent=a.find_parent("tr")
                    context=parent.get_text(" ",strip=True)[:1000] if parent else title
                    if title and href!=entry["url"]:found.append((context,href,""))
            seen=set()
            count=0
            for title,url,date in found:
                parsed=urlsplit(url)
                if parsed.scheme not in {"http","https"} or not parsed.hostname or url in seen:continue
                if not rule.matches(SimpleNamespace(title=title,url=url,published_at=date)):continue
                results.append({"title":title[:300],"url":url,"publisher":entry["name"],"date":date,
                                "source_type":"Dedicated public collection","collection_url":entry["url"],
                                "collection_kind":entry["kind"]})
                seen.add(url);count+=1
                if count>=rows:break
        except Exception as exc:
            failures.append(entry["name"]+": "+str(exc)[:150])
    if not results and failures:raise RuntimeError("; ".join(failures))
    return results[:max(rows,12)]


def national_archives(query,rows):
    key=os.getenv("NARA_API_KEY","").strip()
    if not key:return []
    data=read_json("https://catalog.archives.gov/api/v2/records/search",
        {"q":query,"availableOnline":"true"},{"x-api-key":key,"Accept":"application/json"})
    result=[]
    for hit in data.get("body",{}).get("hits",{}).get("hits",[])[:rows]:
        record=hit.get("_source",{}).get("record",{})
        ident=str(record.get("naId") or hit.get("_id") or "")
        if not ident.isdigit() or not record.get("title"):continue
        result.append({"title":as_text(record["title"]),"publisher":"National Archives",
            "url":"https://catalog.archives.gov/id/"+ident,"source_type":"National Archives Catalog",
            "snippet":plain(record.get("scopeAndContentNote"))[:2000],"collection_id":ident,
            "reported_license":as_text(record.get("useRestriction",{}).get("status"))})
    return result

def courtlistener(query,rows):
    """Read-only v4 legal search. Search each relevant data type separately."""
    token=os.getenv("COURTLISTENER_API_TOKEN","").strip()
    if not token:return []
    headers={"Authorization":"Token "+token,"Accept":"application/json"}
    kinds={"o":"opinion","r":"federal docket with filings","rd":"federal filing","d":"federal docket","oa":"oral argument"}
    # Keep searches bounded, and make semantic mode opt-in for opinions only.
    # Do not create alerts, buy PACER documents, or send credentials to downloads.
    result=[]; seen=set(); failures=[]
    configured=os.getenv("COURTLISTENER_SEARCH_TYPES","o,r,oa")
    selected=list(dict.fromkeys(k.strip() for k in configured.split(",") if k.strip() in kinds))
    for kind in selected:
        label=kinds[kind]
        params={"q":query,"type":kind}
        if kind=="o" and os.getenv("COURTLISTENER_SEMANTIC","").lower() in {"1","true","yes"}:
            params["semantic"]="true"
        try:
            data=read_json("https://www.courtlistener.com/api/rest/v4/search/",params,headers)
        except Exception as exc:
            failures.append(kind+": "+type(exc).__name__)
            if getattr(getattr(exc,"response",None),"status_code",None)==429:break
            continue
        for row in data.get("results",[])[:rows]:
            if not isinstance(row,dict):continue
            path=str(row.get("absolute_url") or "")
            if not path.startswith(("/opinion/","/docket/","/audio/")):continue
            title=as_text(row.get("caseName") or row.get("caseNameFull"))
            if not title:continue
            url=urljoin("https://www.courtlistener.com",path)
            nested=[]
            for field in ("opinions","recap_documents"):
                values=row.get(field) or []
                if isinstance(values,list):nested.extend(v for v in values if isinstance(v,dict))
            media=[]
            for record in [row]+nested:
                if record.get("is_available") is False or record.get("blocked") is True:continue
                for field in ("local_path","filepath_local","download_url"):
                    val=record.get(field)
                    if not isinstance(val,str) or not val:continue
                    if field!="download_url" and not val.startswith(("http://","https://","//")):
                        val=urljoin("https://storage.courtlistener.com/",val.lstrip("/"))
                    parsed=urlsplit(val)
                    if parsed.scheme in {"http","https"} and parsed.hostname and parsed.path.lower().endswith(DOCUMENT+AUDIO):
                        media.append(val)
            entry={"title":title,"publisher":as_text(row.get("court") or "CourtListener"),
                "url":url,"source_type":"CourtListener "+label,
                "date":as_text(row.get("dateFiled") or row.get("dateArgued")),
                "docket_number":as_text(row.get("docketNumber")),
                "citation":row.get("citation",[]),"court_id":row.get("court_id"),
                "courtlistener_search_type":kind,"more_docs":bool(row.get("more_docs")),
                "snippet":plain(row.get("snippet") or " ".join(as_text(v.get("snippet")) for v in nested))[:2000],
                "media_candidates":list(dict.fromkeys(media))}
            if url in seen:
                existing=next(v for v in result if v["url"]==url)
                existing["media_candidates"]=list(dict.fromkeys(existing["media_candidates"]+entry["media_candidates"]))
                existing["more_docs"]=existing["more_docs"] or entry["more_docs"]
                continue
            seen.add(url);result.append(entry)
    if failures and not result:raise RuntimeError("CourtListener search unavailable: "+"; ".join(failures))
    # Keep one result from each available data type before taking extra hits.
    # This prevents a large opinion set from displacing recordings/filings.
    buckets={}
    for entry in result:buckets.setdefault(entry["courtlistener_search_type"],[]).append(entry)
    ordered=[]
    while buckets:
        for kind in list(buckets):
            ordered.append(buckets[kind].pop(0))
            if not buckets[kind]:del buckets[kind]
    return ordered[:max(rows,len(kinds))]

def optional_provider_status():
    return {"national_archives":bool(os.getenv("NARA_API_KEY","").strip()),
            "courtlistener":bool(os.getenv("COURTLISTENER_API_TOKEN","").strip()),
            "muckrock_authenticated":bool(os.getenv("MUCKROCK_ACCESS_TOKEN","").strip() or
                (os.getenv("MUCKROCK_USERNAME","").strip() and os.getenv("MUCKROCK_PASSWORD","").strip()))}

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description="Check configured public collections without printing credentials.")
    parser.add_argument("--status",action="store_true",help="Show configured providers and collection URLs; no network requests.")
    args=parser.parse_args()
    print(json.dumps({"optional_credentials_configured":optional_provider_status(),"collections":collection_entries()},indent=2))
