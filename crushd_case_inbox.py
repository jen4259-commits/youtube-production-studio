"""Private discovery inbox. Capture leads, not facts or approved episodes."""
from __future__ import annotations
import argparse,hashlib,json,re
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from contextlib import redirect_stdout
import sys

def default_root():
    return Path.home()/"Desktop"/"JiN-Xd_Production_Library"/"00_Case_Discovery_Inbox"

def normalized(title):
    return " ".join(re.findall(r"\w+",str(title).casefold()))

def record(root,title,*,publisher="",url="",query="",reason="",priority=False):
    title=str(title).strip()[:500]; publisher=str(publisher).strip()[:150]
    if not title:return None
    url=str(url or "")
    u=urlsplit(url)
    if u.scheme not in {"http","https"} or not u.hostname or u.username or u.password:url=""
    # Same headline is a lead-level duplicate, not evidence that two cases match.
    key=hashlib.sha256(normalized(title).encode()).hexdigest()[:16]
    slug=re.sub(r"[^a-z0-9]+","_",title.casefold()).strip("_")[:65] or "lead"
    folder=Path(root)/((("PRIORITY_" if priority else "")+slug)+"_"+key)
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    existing=sorted(root.glob("*_"+key))
    if existing:folder=existing[0]
    folder.mkdir(exist_ok=True)
    path=folder/"research_lead.json"
    row=json.loads(path.read_text()) if path.exists() else {
        "lead_id":key,"title_as_discovered":title,"created_at":datetime.now(timezone.utc).isoformat(),
        "status":"unverified_research_lead","catalog_match":"not_checked","episode_id":None,
        "private_only":True,"publication_approved":False,"priority":False,"observations":[]}
    row["priority"]=bool(priority or row["priority"])
    obs={"publisher":publisher,"url":url,"originating_query":str(query)[:500],"reason":str(reason)[:300]}
    if obs not in row["observations"]:row["observations"].append(obs)
    tmp=folder/"research_lead.tmp"
    tmp.write_text(json.dumps(row,indent=2,ensure_ascii=False),encoding="utf-8");tmp.replace(path)
    return folder

FILTER=re.compile(r"\[SOURCE-FILTER\] Skipped third-party news/commentary lead:\s*(?:\[([^\]]+)\]\s*)?(.+)")
def capture_line(root,line,query=""):
    m=FILTER.search(line)
    if not m:return None
    publisher,title=m.groups()
    return record(root,title,publisher=publisher or "",query=query,reason="legacy filter; title may be truncated",
                  priority="11-year-old boy shoots intruder" in title.casefold())

class DiscoveryTee:
    """Preserve console output while harvesting the legacy filter's logged titles."""
    def __init__(self,stream,root,query):
        self.stream=stream;self.root=root;self.query=query;self.pending=""
    def write(self,text):
        n=self.stream.write(text)
        self.pending+=text
        while "\n" in self.pending:
            line,self.pending=self.pending.split("\n",1)
            try:capture_line(self.root,line,self.query)
            except (OSError,ValueError,TypeError) as e:self.stream.write("Case inbox warning: "+str(e)[:150]+"\n")
        return n
    def flush(self):self.stream.flush()
    def __getattr__(self,name):return getattr(self.stream,name)

def search(agent,subject,suffix,runner,root):
    """Capture rejected titles before they disappear; return original results unchanged."""
    tee=DiscoveryTee(sys.stdout,root,subject+suffix)
    with redirect_stdout(tee):
        rows=list(agent.v133_find_source_leads({"title":subject},query_suffix=suffix,runner=runner))
    if tee.pending:
        try:capture_line(root,tee.pending,subject+suffix)
        except (OSError,ValueError,TypeError):pass
    return rows

def seed(root):
    path=Path(__file__).with_name("data")/"case_discovery_seed_20261208.json"
    rows=json.loads(path.read_text(encoding="utf-8"))
    for r in rows:
        record(root,r["title"],publisher=r["publisher"],url=r.get("url",""),query="Richard Taylor discovery log, 2026-12-08",
               reason="Previously skipped title; may be truncated; linked URL independently located where supplied",priority=r.get("priority",False))
        if r.get("additional_source"):
            record(root,r["title"],publisher="Global News",url=r["additional_source"],query="Follow-up source discovery",reason="Related reporting; case and rights review required",priority=r.get("priority",False))
    title="11-Year-Old Boy Shoots Intruder | NBC News"
    for publisher,url in (
        ("WVTM 13 News","https://www.youtube.com/watch?v=clW2jtv6qFc"),
        ("Associated Press via KSL","https://www.ksl.com/article/39559201"),
    ):
        record(root,title,publisher=publisher,url=url,query="Talladega Alabama April 2016",
               reason="Related reporting; primary records and case status not yet verified",priority=True)
    return len(rows)

def queue(root):
    """Priority overlay only; never edit the master catalog or assign EP IDs."""
    root=Path(root);rows=[]
    for p in sorted(root.glob("*/research_lead.json")):
        try:
            lead=json.loads(p.read_text(encoding="utf-8"))
            rows.append({"lead_id":lead["lead_id"],"title":lead["title_as_discovered"],
                         "folder":p.parent.name,"producer_priority":bool(lead["priority"]),
                         "catalog_match":lead.get("catalog_match","not_checked"),
                         "status":lead.get("status","unverified_research_lead"),
                         "known_source_links":len({o["url"] for o in lead["observations"] if o.get("url")}),
                         "production_ready":False})
        except (OSError,ValueError,KeyError,TypeError):continue
    rows.sort(key=lambda r:(not r["producer_priority"],-r["known_source_links"],r["title"].casefold()))
    result={"private_only":True,"publication_approved":False,"catalog_modified":False,
            "ordering":"Producer priorities first; remaining items are research triage only, not verified production rank.",
            "leads":rows}
    tmp=root/"research_queue.tmp"
    tmp.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    tmp.replace(root/"research_queue.json")
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=default_root())
    p.add_argument("--import-log",type=Path)
    args=p.parse_args()
    count=seed(args.root)
    if args.import_log:
        for line in args.import_log.read_text(encoding="utf-8",errors="replace").splitlines():
            capture_line(args.root,line)
    result=queue(args.root)
    print(f"Imported {count} historical lead entries. {len(result['leads'])} unique title leads in research inbox: {args.root}")
if __name__=="__main__":main()
