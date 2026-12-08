"""Incident-scoped navigation and writer input screening, not fact clearance."""
from google_query import normalize
from urllib.parse import urlsplit

EP02_SEEDS=(
    "https://www.minicounsel.ca/scj/2022/2693",
    "https://www.minicounsel.ca/scj/2022/2764",
    "https://www.minicounsel.ca/scj/2022/2838",
    "https://globalnews.ca/news/8917797/murder-trial-rutherford-dundas-ontario-arson/",
    "https://globalnews.ca/news/8929229/richard-taylor-guilty-murder-mother-stepfather/",
    "https://hamiltonpolice.on.ca/news/male-arrested-in-dundas-double-homicide/",
    "https://www.chch.com/chch-news/richard-taylor-murder-trial-court-hears-taylors-police-interview/",
    "https://www.chch.com/chch-news/accused-murderer-richard-taylor-testifies-in-court/",
    "https://www.chch.com/chch-news/richard-taylor-continues-to-deny-murder-charges-i-did-not-kill-my-mom-and-al/",
    "https://www.chch.com/chch-news/richard-taylor-guilty-of-two-counts-of-first-degree-murder/",
    "https://www.chch.com/chch-news/richard-taylor-double-murder-trial-crown-asks-why-would-someone-fake-a-leg-injury-two-days-before-the-fire/",
    "https://www.chch.com/chch-news/richard-taylor-appeals-double-murder-conviction/",
    "https://www.chch.com/chch-news/court-hears-of-matches-found-at-crime-scene-and-richard-taylors-home/",
    "https://www.chch.com/chch-news/richard-taylor-murder-trial-im-ashamed-of-what-i-did-day-two-of-cross-examination/",
    "https://www.law360.ca/ca/criminal/articles/2531977/murder-appeal-highlights-dying-declaration-fabricated-statements-interview-circumstances",
)
def scope_for(subject,episode=""):
    if normalize(subject)=="richard taylor" and episode in ("EP-02",""):
        return {"subject":"Richard Scott Taylor","jurisdiction":"Ontario, Canada",
                "incident":"2018 Dundas house fire","seeds":EP02_SEEDS,
                "video_leads":(("https://www.youtube.com/watch?v=h-whO_wXmH8","Richard Taylor police interview: Confronted with limp surveillance video"),
                               ("https://www.youtube.com/watch?v=0Dlg13PY8wQ","Richard Taylor police interview: Surveillance flash"),
                               ("https://www.youtube.com/watch?v=khH_J5iJdW8","Richard Taylor trial: police interview excerpt")),
                "mixed_upload_urls":("https://www.youtube.com/watch?v=NeCqSzRA6-Y",
                                     "https://www.youtube.com/watch?v=khH_J5iJdW8"),
                "anchors":("carla rutherford","alan rutherford","dundas","greening court","richard scott taylor","2026 onca 565")}
    return None

def matches_scope(scope,title,body):
    if not scope:return True
    text=" "+normalize(str(title)+" "+str(body))+" "
    # Explicit incident markers, not the shared name or generic legal vocabulary.
    if " richard e taylor " in text and not any(" "+a+" " in text for a in scope["anchors"]):
        return False
    strong=("carla rutherford","alan rutherford","richard scott taylor","2026 onca 565")
    if " richard taylor " in text and any(" "+a+" " in text for a in ("2022 onsc 2693","2022 onsc 2764","2022 onsc 2838")) and " ontario " in text:
        return True  # Specific trial ruling navigation; not claim approval.
    return any(" "+a+" " in text for a in strong) or (
        " richard taylor " in text and any(" "+a+" " in text for a in ("dundas","greening court")))

def recording_matches(scope,row):
    if not scope:return True
    if row.get("url") in {url for url,_ in scope.get("video_leads",())}:
        # Producer's case-specific exhibit link; candidate only, not identity/rights clearance.
        return True
    return matches_scope(scope,row.get("title","")," ".join(str(c.get("text","")) for c in row.get("cues",[])))

def page_metadata_only(row):
    host=(urlsplit(row.get("url","")).hostname or "").lower()
    body=str(row.get("content",""))
    return host in {"www.youtube.com","youtube.com","youtu.be","m.youtube.com","vimeo.com"} and len(body)<1200

def split_records(records,scope):
    usable=[];quarantine=[]
    for row in records:
        if page_metadata_only(row):
            quarantine.append(dict(row,writer_exclusion="Video page metadata only; use actual transcript and review original media."))
        elif not matches_scope(scope,row.get("title",""),row.get("content","")):
            quarantine.append(dict(row,writer_exclusion="Incident identity not established; retain as separate research lead."))
        else:usable.append(row)
    return usable,quarantine
