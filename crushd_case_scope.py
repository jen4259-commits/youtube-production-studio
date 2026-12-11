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
EPSO_GUSTAFSON_RELEASE="https://epcsheriffsoffice.com/sheriffs-office-provides-update-on-abandoned-vehicle-and-obstruction-incident/"
EPSO_GUSTAFSON_VIDEOS=tuple(("https://www.youtube.com/watch?v="+v,"El Paso County Sheriff's Office bodycam — November 30, 2026, part "+str(i)) for i,v in enumerate(("r_KiAEUTUOw","PyChDpp7imY","zzWj9E0GLmw"),1))

def scope_for(subject,episode=""):
    if normalize(subject)=="alexis gustafson":
        return {"subject":"Alexis Gustafson","jurisdiction":"El Paso County, Colorado, United States",
                "incident":"November 30 2026 abandoned vehicle obstruction incident",
                "seeds":(EPSO_GUSTAFSON_RELEASE,
                    "https://krdo.com/news/2026/12/04/watch-el-paso-county-sheriffs-office-released-bodycam-footage-from-viral-video-involving-deputy-mother-child/",
                    "https://www.cbsnews.com/colorado/news/el-paso-colorado-sheriff-deputy-body-camera-footage-viral-arrest/",
                    "https://www.koaa.com/news/local-news/el-paso-county-sheriffs-office-responds-to-viral-video-showing-woman-being-arrested-with-child-nearby",
                    "https://krdo.com/news/13-investigations/2026/12/08/brett-falgoust-epso-viral-video/",
                    "https://krdo.com/news/13-investigations/2026/12/08/krdo13-investigates-mother-in-viral-el-paso-county-deputy-video-speaks-out-calls-for-deputys-firing/"),
                "authority_seeds":{
                    "https://public.powerdms.com/ElPasoCSO/documents/1812278":("policy 501","reasonable use of force","el paso county sheriff"),
                    "https://www.leg.colorado.gov/bills/SB26-190":("sb26 190","release information","became law"),
                    "https://epcsheriffsoffice.com/services/records-video-request/":("how to request records","records unit","el paso county sheriff"),
                    "https://epcsheriffsoffice.com/contact/internal-affairs-unit/":("internal affairs","el paso county sheriff"),
                },
                "video_leads":EPSO_GUSTAFSON_VIDEOS,
                "official_video_only":True,
                "mixed_upload_urls":("https://www.youtube.com/watch?v=mMSndvKHnUM","https://www.youtube.com/watch?v=i0UKFG_rYOI","https://www.youtube.com/watch?v=87B7XUL9ih4"),
                "anchors":("alexis gustafson","november 30 2026","abandoned vehicle","el paso county")}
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
    if scope.get("subject")=="Alexis Gustafson":
        return (" alexis gustafson " in text and " el paso county " in text) or (
            " el paso county " in text and " abandoned vehicle " in text and " november 30 2026 " in text and " obstruct" in text)
    # Explicit incident markers, not the shared name or generic legal vocabulary.
    if " richard e taylor " in text and not any(" "+a+" " in text for a in scope["anchors"]):
        return False
    strong=("carla rutherford","alan rutherford","richard scott taylor","2026 onca 565")
    if " richard taylor " in text and any(" "+a+" " in text for a in ("2022 onsc 2693","2022 onsc 2764","2022 onsc 2838")) and " ontario " in text:
        return True  # Specific trial ruling navigation; not claim approval.
    return any(" "+a+" " in text for a in strong) or (
        " richard taylor " in text and any(" "+a+" " in text for a in ("dundas","greening court")))

def authority_matches(scope,url,title,body):
    """An exact, case-selected authority URL plus document markers is a research lead,
    not proof that the authority is controlling, current, or dispositive."""
    markers=(scope or {}).get("authority_seeds",{}).get(url)
    if not markers:return False
    text=normalize(str(title)+" "+str(body))
    return all(normalize(marker) in text for marker in markers)

def recording_matches(scope,row):
    if not scope:return True
    if row.get("url") in {url for url,_ in scope.get("video_leads",())}:
        # Producer's case-specific exhibit link; candidate only, not identity/rights clearance.
        return True
    if scope.get("official_video_only"):return False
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
        elif not (matches_scope(scope,row.get("title",""),row.get("content","")) or authority_matches(scope,row.get("url",""),row.get("title",""),row.get("content",""))):
            quarantine.append(dict(row,writer_exclusion="Incident identity not established; retain as separate research lead."))
        else:usable.append(row)
    return usable,quarantine
