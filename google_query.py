"""Google-style query syntax for public-source discovery.

Providers differ in their search semantics. Preserve explicit operators in
outbound queries and enforce them against retrieved records locally. Never
interpret a word like "breaking" as part of a person's name or an exact phrase.
"""
from __future__ import annotations
from datetime import date, datetime
from email.utils import parsedate_to_datetime
import re
from urllib.parse import urlsplit

MODIFIERS = {"breaking","latest","today","news","recent","updates"}
STOP = {"a","an","the","in","of","on","at","and","for","to"}
FILTERS = {"site","filetype","intitle","inurl","after","before"}
LEX = re.compile(r'(?:(?:-?(?:site|filetype|intitle|inurl|after|before):)?-?"[^"]*"|[()]|-?[^\s()"]+)', re.I)

def normalize(value):
    return " ".join(re.findall(r"\w+", str(value).casefold()))

def concepts(value):
    text=normalize(value)
    text=re.sub(r"\bnew york(?: city)?\b", "nyc",text)
    text=re.sub(r"\b(?:kill(?:ed|ing|s)?|murder(?:ed|s)?|homicides?|fatal(?:ly)?|deadly|slain|death|died)\b","fatality",text)
    text=re.sub(r"\b(?:stab(?:bed|bing|s)?|knife attack)\b","stabbing",text)
    text=re.sub(r"\b(?:shoot(?:ing|s)?|shot|gunfire)\b","shooting",text)
    text=re.sub(r"\b(?:subways?|metro|underground|mta|train station|train platform)\b","subway",text)
    text=re.sub(r"\bbody\s*cam(?:era)?s?\b|\bbody[- ]worn cameras?\b","bodycam",text)
    text=re.sub(r"\b(?:arrest(?:ed|s)?|detained|taken into custody)\b","arrest",text)
    text=re.sub(r"\b(?:chase|pursuit)s?\b","pursuit",text)
    words=set(text.split())
    if words & {"manhattan","brooklyn","queens","bronx"} or "staten island" in text:
        words.add("nyc")
    return words - MODIFIERS - STOP

def record_date(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError,TypeError):
        try:return parsedate_to_datetime(str(value)).date()
        except (ValueError,TypeError,OverflowError):return None

def has_operators(query):
    return bool(re.search(r'["()]|\b(?:OR|AND|NOT)\b|(?:^|\s)-\S|\b(?i:site|filetype|intitle|inurl|after|before):',str(query)))

class SearchQuery:
    """Implicit AND; uppercase OR/AND/NOT, minus exclusions, grouped expressions,
    explicit phrases, site, filetype, intitle, inurl and ISO date filters.
    Unknown publication dates do not satisfy date filters.
    """
    def __init__(self, query):
        self.raw=str(query).strip()
        if self.raw.count('"')%2:raise ValueError("Unclosed quoted search phrase.")
        tokens=LEX.findall(self.raw)
        self.tokens=tokens
        self.index=0
        self.tree=self._or() if tokens else ("true",)
        if self.index!=len(tokens):raise ValueError("Unexpected search token: "+tokens[self.index])
        self.explicit=has_operators(self.raw)
        self.has_date=any(re.match(r"^-?(?:after|before):",t,re.I) for t in tokens)

    def peek(self):
        return self.tokens[self.index] if self.index<len(self.tokens) else None

    def take(self):
        value=self.peek()
        if value is not None:self.index+=1
        return value

    def _or(self):
        nodes=[self._and()]
        while self.peek()=="OR":
            self.take();nodes.append(self._and())
        return nodes[0] if len(nodes)==1 else ("or",*nodes)

    def _and(self):
        nodes=[]
        while self.peek() not in (None,")","OR"):
            if self.peek()=="AND":
                if not nodes:raise ValueError("AND needs a preceding term.")
                self.take()
                if self.peek() in (None,")","OR","AND"):raise ValueError("AND needs a following term.")
            nodes.append(self._atom())
        if not nodes:raise ValueError("Missing search term.")
        # Canonicalize contiguous unquoted words together, so New York City
        # and body camera are concept aliases, not three/two unrelated words.
        merged=[]
        for node in nodes:
            if merged and merged[-1][0]=="word" and node[0]=="word":
                merged[-1]=("word",merged[-1][1]+" "+node[1])
            else:
                merged.append(node)
        return merged[0] if len(merged)==1 else ("and",*merged)

    def _atom(self):
        value=self.take()
        if value in (None,")","OR","AND"):raise ValueError("Missing search term.")
        if value=="NOT" or value=="-":return ("not",self._atom())
        if value=="(":
            node=self._or()
            if self.take()!=")":raise ValueError("Unclosed search group.")
            return node
        if value.startswith("-"):return ("not",self._term(value[1:]))
        return self._term(value)

    def _term(self,value):
        key,sep,operand=value.partition(":")
        if sep and key.lower() in FILTERS:
            key=key.lower();operand=operand.strip('"')
            if not operand:raise ValueError("Missing value for "+key+":")
            if key in {"after","before"}:
                try:date.fromisoformat(operand)
                except ValueError:raise ValueError("Dates must use YYYY-MM-DD.") from None
            return ("filter",key,operand)
        if value.startswith('"') and value.endswith('"'):
            return ("phrase",normalize(value[1:-1]))
        return ("word",value)

    def registry_text(self):
        # Registry APIs often do not understand web operators. Retrieve on
        # positive terms; apply the complete original expression afterwards.
        def collect(node):
            kind,*args=node
            if kind in {"and","or"}:
                return [v for child in args for v in collect(child)]
            if kind in {"word","phrase"}:
                return [args[0]]
            if kind=="filter" and args[0]=="intitle":
                return [args[1]]
            return []
        return " ".join(dict.fromkeys(collect(self.tree)))

    def matches(self, record):
        title=str(getattr(record,"title","") or "")
        snippet=str(getattr(record,"snippet","") or "")
        body=str(getattr(record,"content","") or "")
        url=str(getattr(record,"url","") or "")
        published=record_date(getattr(record,"published_at",""))
        text=" ".join((title,snippet,body))
        words=concepts(text)
        norm=normalize(text)
        parsed=urlsplit(url)
        def evaluate(node):
            kind,*args=node
            if kind=="true":return True
            if kind=="and":return all(evaluate(n) for n in args)
            if kind=="or":return any(evaluate(n) for n in args)
            if kind=="not":return not evaluate(args[0])
            if kind=="phrase":return bool(args[0]) and f" {args[0]} " in f" {norm} "
            if kind=="word":
                required=concepts(args[0])
                return required <= words
            key,value=args
            value=value.casefold()
            if key=="site":
                wanted=value.removeprefix("https://").removeprefix("http://").rstrip("/")
                domain,_,path=wanted.partition("/")
                host=(parsed.hostname or "").casefold()
                return (host==domain or host.endswith("."+domain)) and (not path or parsed.path.casefold().startswith("/"+path))
            if key=="filetype":
                ext=value.lstrip(".")
                metadata=getattr(record,"metadata",{}) or {}
                fmt=str(metadata.get("format","")).casefold()
                return parsed.path.casefold().endswith("."+ext) or fmt==ext
            if key=="intitle":return f" {normalize(value)} " in f" {normalize(title)} "
            if key=="inurl":return value in url.casefold()
            if key in {"after","before"}:
                if published is None:return False
                boundary=date.fromisoformat(value)
                return published>=boundary if key=="after" else published<boundary
            return False
        return evaluate(self.tree)

def matches(query, record):
    return SearchQuery(query).matches(record)

def expand_topic(query):
    """Bounded alternatives, never rewrite explicit Boolean expressions."""
    raw=str(query).strip()
    if not raw:return []
    parsed=SearchQuery(raw)
    if parsed.explicit:return [raw]
    clean=" ".join(w for w in normalize(raw).split() if w not in MODIFIERS)
    if not clean:return [raw]
    expanded=re.sub(r"\bnyc\b","New York City",clean)
    variants=[clean,expanded+" incident"]
    if "subway" in clean and concepts(clean)&{"fatality","stabbing","shooting"}:
        variants.append(re.sub(r"\b(?:killing|murder|homicide|fatality|death)\b","fatal",expanded))
        variants.append(re.sub(r"\bsubway\b","MTA train platform",expanded))
    return list(dict.fromkeys(variants))
