"""Free public Google Trending Now RSS. Not a YouTube Search measurement."""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
import re
from xml.etree import ElementTree as ET
import requests

FEED="https://trends.google.com/trending/rss?geo=US"
LEGAL=re.compile(r"\b(?:police|bodycam|body camera|court|trial|verdict|lawsuit|arrest|criminal|crime|judge|jury|sentenc(?:e|ing)|prosecutor|indictment|sheriff|homicide|murder|shooting|interrogation|dashcam|legal)\b",re.I)
def norm(s):
    return " ".join(re.findall(r"\w+",str(s).casefold()))

def parse(data,now=None):
    now=now or datetime.now(timezone.utc)
    if len(data)>2_000_000: raise ValueError("RSS exceeds size limit")
    if b"<!DOCTYPE" in data.upper(): raise ValueError("Unexpected RSS document type")
    root=ET.fromstring(data)
    if root.tag!="rss" or root.find("channel") is None:
        raise ValueError("Expected Google Trending Now RSS")
    rows=[]; seen=set(); fresh=0
    for entry in root.findall("./channel/item"):
        title=(entry.findtext("title") or "").strip()
        pub=entry.findtext("pubDate") or ""
        try:
            dt=parsedate_to_datetime(pub)
            if dt.tzinfo is None or not timedelta(minutes=-15)<=now-dt<=timedelta(hours=24):continue
        except (TypeError,ValueError,OverflowError):continue
        fresh+=1
        key=norm(title)
        if not key or key in seen:continue
        related=[(n.text or "").strip() for n in entry.iter() if n.tag.rsplit("}",1)[-1]=="news_item_title"]
        traffic=next((n.text or "" for n in entry.iter() if n.tag.rsplit("}",1)[-1]=="approx_traffic"),"")
        if not LEGAL.search(" ".join([title,*related])):continue
        rows.append({"term":title,"traffic":traffic or "Not supplied","published":pub,
                     "related":related[:5],"property":"Google Search","geo":"US",
                     "observed_at":now.isoformat()})
        seen.add(key)
    if not fresh:raise ValueError("Feed contains no observations dated in the last 24 hours")
    return rows[:12]

def fetch(now=None):
    now=now or datetime.now(timezone.utc)
    try:
        with requests.get(FEED,headers={"Accept":"application/rss+xml, application/xml"},
                          timeout=(5,15),stream=True,allow_redirects=False) as response:
            if response.status_code!=200:raise RuntimeError("HTTP "+str(response.status_code))
            data=bytearray()
            for chunk in response.iter_content(65536):
                data.extend(chunk)
                if len(data)>2_000_000:raise ValueError("RSS exceeds size limit")
        return parse(bytes(data),now),""
    except Exception as exc:
        return [],str(exc)[:400]

def matches(title, rows):
    padded=" "+norm(title)+" "
    return [r for r in rows if len(norm(r["term"]))>=4 and " "+norm(r["term"])+" " in padded]
