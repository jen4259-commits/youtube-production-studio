#!/usr/bin/env python3
"""Build Consolidated JiN-Xd_Production_Library & EP-201..EP-300 Slate in 5 TB Cloud Vault.

Populates EP-201..EP-300 without duplicating any EP-01..EP-200 case, pairs slots with
daily buzzwords, separates viral/crazy-family & lighter shocking cases alongside
past-10-year (2016-2026) high-impact investigations, and enforces mutable_legal_ttl_sec=0.
"""
from __future__ import annotations

import csv
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

LOCAL_LIB = Path.home() / "Desktop" / "JiN-Xd_Production_Library"
VAULT_ROOT = Path.home() / "Library" / "CloudStorage" / "GoogleDrive-jen4259@gmail.com" / "My Drive" / "JiNXd_Studio_5TB"
VAULT_LIB = VAULT_ROOT / "JiN-Xd_Production_Library"

CURATED_201_TO_234: List[Dict[str, Any]] = [
    # EP-201..204 preserved existing active assignments
    {"ep": "EP-201", "slug": "Alexis_Gustafson", "title": "Deputy Throws Mother to the Ground Over a Parked Car: Alexis Gustafson", "year": "2024-2026", "tone": "VIRAL_ACCOUNTABILITY_BODYCAM", "jurisdiction": "El Paso County Sheriff's Office, Colorado", "lead_source": "Desktop/JiN-Xd_Production_Library/episodes/EP-201_Alexis_Gustafson", "hook": "Towing dispute escalates in seconds while bystander/daughter screams; primary sheriff release + bodycam comparison.", "keywords": ["bodycam", "deputy", "towing dispute", "excessive force"]},
    {"ep": "EP-202", "slug": "Chris_Gaither_11yo_Intruder", "title": "11-Year-Old Boy Stops Armed Home Intruder & Speaks on 911: Chris Gaither", "year": "2016-2026", "tone": "VIRAL_HUMAN_GRIPPING", "jurisdiction": "Talladega, Alabama", "lead_source": "00_Case_Discovery_Inbox/PRIORITY_11_year_old_boy_shoots_intruder_nbc_news_827edf3156eea6c5", "hook": "Home break-in survival story and dispatch audio inside the Inbox priority queue.", "keywords": ["911", "home intruder", "hero", "bodycam"]},
    {"ep": "EP-203", "slug": "Jacky_Jie_Cai_Liang_Subway", "title": "12-Year-Old Charged After Fatal Brooklyn Attack: Jacky (Jie Cai) Liang", "year": "2025-2026", "tone": "HIGH_STAKES_INVESTIGATION", "jurisdiction": "Brooklyn, New York / Family Court & DA", "lead_source": "00_Case_Discovery_Inbox/jacky_liang_subway_killing_explained_murder_charge_family_court_67d4215e", "hook": "Five Inbox discovery files tracking the fatal subway attack, surveillance lead, and juvenile charging divide.", "keywords": ["subway", "family court", "surveillance", "ny da"]},
    {"ep": "EP-204", "slug": "Audre_King_Page_County", "title": "Page County Traffic Stop Release: Audre King Bodycam Audit", "year": "2026", "tone": "BODYCAM_AUDIT", "jurisdiction": "Page County Sheriff's Office, Virginia", "lead_source": "00_Case_Discovery_Inbox/Evidence_Acquisition/EP-204", "hook": "FOIA draft + sheriff release lead pending direct agency Custodian file.", "keywords": ["bodycam", "traffic stop", "foia", "released"]},

    # EP-205..225 Heavy Death-Gripping Recent (2016-2026) Cases — ZERO overlap with EP-01..EP-200
    {"ep": "EP-205", "slug": "Tomasz_Kosowski_Missing_Attorney", "title": "The Plastic Surgeon Who Represented Himself in Murder Court: FL v. Tomasz Kosowski", "year": "2023-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Pinellas County, Florida", "lead_source": "00_Case_Discovery_Inbox/live_surgeon_s_secret_murder_trial_day_1_fl_v_tomasz_kosowski_fc86879082b47c99", "hook": "Missing attorney Steven Cozzi vanishes from a law-office bathroom after billing litigation; surveillance & pro se trial ending Nov 2026.", "keywords": ["murder trial", "missing body", "surveillance", "self represented"]},
    {"ep": "EP-206", "slug": "Luigi_Mangione_Altoona_Bodycam", "title": "'That's 100% Him': The Unsealed Altoona McDonald's Bodycam of Luigi Mangione", "year": "2024-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Altoona PA / New York State & Federal Dockets", "lead_source": "Daily Buzz / Law&Crime Live Lead (xKdEeARlA_k)", "hook": "Newly unsealed multi-officer McDonald's arrest bodycams, backpack search, suppression hearings & parallel dockets.", "keywords": ["bodycam footage", "released", "court", "manhunt"]},
    {"ep": "EP-207", "slug": "Abigail_Zwerner_v_Ebony_Parker", "title": "Four Warnings Ignored: Teacher Shot by 6-Year-Old Student (Abigail Zwerner Civil Trial)", "year": "2023-2026", "tone": "DEATH_GRIPPING_ACCOUNTABILITY", "jurisdiction": "Newport News Circuit Court, Virginia", "lead_source": "00_Case_Discovery_Inbox/READY_NEXT_Abigail_Zwerner_6_Year_Old_School_Shooting", "hook": "Classroom surveillance aftermath & multi-witness civil trial over unsearched backpack warnings.", "keywords": ["school shooting", "civil trial", "evidence", "court"]},
    {"ep": "EP-208", "slug": "Blaise_Taylor_Poison_Playbook", "title": "The Poison Playbook: NFL Scout Sentenced Twice to Life (TN v. Blaise Taylor)", "year": "2023-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Davidson County Criminal Court, Tennessee", "lead_source": "00_Case_Discovery_Inbox/sentencing_tn_v_blaise_taylor_the_poison_playbook_murder_trial_9ed9ce7c83dec269", "hook": "Pregnant girlfriend and unborn child fatal poisoning investigation, covert recordings & September 2026 sentencing.", "keywords": ["murder trial", "sentencing", "poisoning", "digital evidence"]},
    {"ep": "EP-209", "slug": "Tyler_Robinson_Utah_Hearings", "title": "Cameras & Motions Unsealed: Inside UT v. Tyler Robinson (Utah Valley Docket)", "year": "2025-2026", "tone": "BREAKING_COURT_AUDIT", "jurisdiction": "Utah County 4th District Court", "lead_source": "00_Case_Discovery_Inbox/live_hearing_ut_v_tyler_robinson_day_5_charlie_kirk_assassi_264ef0e4d67e", "hook": "2026 preliminary hearings, media-access fights, and capital pretrial motions.", "keywords": ["court", "hearing", "unsealed", "preliminary"]},
    {"ep": "EP-210", "slug": "Sarah_Boone_Suitcase_Appeals", "title": "The Phone Videos & Pro Se Letters: Inside Florida v. Sarah Boone", "year": "2020-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Orange County, Florida / 6th DCA", "lead_source": "2024 Trial + 2025-2026 Appellate Docket", "hook": "911 call, Winter Park detective interrogation, suitcase phone video & ongoing 2026 appellate filings.", "keywords": ["interrogation", "911 call", "bodycam", "appeal"]},
    {"ep": "EP-211", "slug": "Stephan_Sterns_Madeline_Soto", "title": "Last-Minute Plea Before Capital Jury Selection: Stephan Sterns (Madeline Soto)", "year": "2024-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Osceola County, Florida", "lead_source": "Kissimmee PD Bodycam + July 2025 Plea Docket", "hook": "Highway camera, apartment elevator timeline & digital evidence forcing life without parole plea.", "keywords": ["interrogation", "cctv", "sentence", "missing"]},
    {"ep": "EP-212", "slug": "Donna_Adelson_Matriarch_Plot", "title": "The Hot-Mic Bump & Wiretaps: Trial of Matriarch Donna Adelson (Dan Markel Case)", "year": "2016-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Leon County Circuit Court, Florida", "lead_source": "Dolce Vita FBI Wiretaps + 2025 Trial Record", "hook": "Miami airport arrest at boarding gate, family jail calls & 2025 murder-for-hire verdict.", "keywords": ["wiretap", "arrest", "murder trial", "conspiracy"]},
    {"ep": "EP-213", "slug": "Natalie_Cochran_Ponzi_Poison", "title": "The Fake Defense Contractor & Insulin Bottle: West Virginia v. Natalie Cochran", "year": "2019-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Raleigh County, West Virginia", "lead_source": "Federal Ponzi Docket + 2025 WV Murder Verdict", "hook": "Exhumation forensics & Ponzi paper trail catching a pharmacist spouse days after her husband collapsed.", "keywords": ["forensic", "exhumation", "murder trial", "ponzi"]},
    {"ep": "EP-214", "slug": "Christopher_Scholtes_Arizona_Text_Logs", "title": "Police PlayStation & Smart-Home Logs: The Christopher Scholtes Hot-Car Case", "year": "2024-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Pima County Superior Court, Arizona", "lead_source": "Marana PD Bodycam + Oct/Nov 2025 Docket", "hook": "Doorbell camera timestamps, ignored spouse texts, October 2025 plea & November 2025 post-plea death.", "keywords": ["bodycam", "ring camera", "text logs", "marana"]},
    {"ep": "EP-215", "slug": "Taylor_Schabusiness_Courtroom_Bodycam", "title": "'Is This Blood?': Green Bay Bodycam & Courtroom Chaos (WI v. Taylor Schabusiness)", "year": "2022-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Brown County, Wisconsin", "lead_source": "00_Case_Discovery_Inbox/is_this_blood_bodycam_shows_arrest_of_taylor_schabusiness_aft_af0c360e77", "hook": "Unblurred basement search bodycam, interrogation admissions & 2025 appellate dismissal.", "keywords": ["bodycam", "interrogation", "courtroom", "verdict"]},
    {"ep": "EP-216", "slug": "Melody_Walker_Farris_Burn_Pile", "title": "Who Lit the Burn Pile? Phone Data & Son's Testimony (GA v. Melody Walker Farris)", "year": "2018-2025", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Cherokee County, Georgia", "lead_source": "2024 Trial Audio & Dec 2024 Sentencing", "hook": "Farm burn-pile bone fragment + basement bullet discovery + stunning courtroom allocution outburst.", "keywords": ["trial", "forensic", "wiretap", "family"]},
    {"ep": "EP-217", "slug": "Rachel_Morin_DNA_Trail", "title": "Doorbell Camera in LA Solved a Maryland Trail Murder: Rachel Morin", "year": "2023-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Harford County, Maryland", "lead_source": "2025 Jury Trial & Aug 2025 Sentencing", "hook": "Ma & Pa Trail genetic genealogy link matching an unsealed Los Angeles home-invasion Ring clip.", "keywords": ["dna", "ring camera", "trial", "caught"]},
    {"ep": "EP-218", "slug": "Audrii_Cunningham_Trinity_River", "title": "The Bright Red Backpack & Dam Camera: Don Steven McDougal (Audrii Cunningham)", "year": "2024-2025", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Polk County, Texas", "lead_source": "Jan 2025 Capital Plea & BWC Search Log", "hook": "Missing school bus pickup that led divers and Texas Rangers to a Trinity River stone knot.", "keywords": ["amber alert", "missing", "search", "plea"]},
    {"ep": "EP-219", "slug": "Jose_Ibarra_Laken_Riley_Data", "title": "Watch Strava, Campus Cameras & Dumpster DNA: Inside the Laken Riley Prosecution", "year": "2024-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Athens-Clarke County, Georgia", "lead_source": "Bench Trial Record + March 2026 New-Trial Denial", "hook": "Apple Watch 911 SOS call, bus-stop dashcam, TrueAllele DNA & March 2026 post-conviction denial.", "keywords": ["911", "dna", "watch data", "court"]},
    {"ep": "EP-220", "slug": "Ashley_Benefield_Black_Swan", "title": "Custody Battle or Self-Defense Trap? The 'Black Swan' Trial (Ashley Benefield)", "year": "2020-2025", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Manatee County, Florida", "lead_source": "2024 Manslaughter Verdict & 20-Yr Sentence", "hook": "Competing digital diaries, stand-your-ground failure & ballistic trajectory reconstruction.", "keywords": ["trial", "self defense", "family dispute", "ballistics"]},
    {"ep": "EP-221", "slug": "Mica_Miller_Federal_Stalking_Docket", "title": "GPS Trackers & 911 Plea Before Lumber River: The Federal Case Against JP Miller", "year": "2024-2026", "tone": "DEATH_GRIPPING_MYSTERY", "jurisdiction": "Robeson County NC / U.S. District Court SC", "lead_source": "911 Call Audio + Federal Cyberstalking Indictment", "hook": "Separating confirmed medical examiner rulings from unsealed federal stalking & false-statement counts.", "keywords": ["911", "federal indictment", "stalking", "audio"]},
    {"ep": "EP-222", "slug": "Courtney_Clenney_Elevator_Logs", "title": "Elevator Surveillance & 911 Tapes Before the August 2026 Plea: Courtney Clenney", "year": "2022-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Miami-Dade Circuit Court, Florida", "lead_source": "Miami PD Bodycam + Aug 2026 Plea Record", "hook": "Four years of domestic-assault bodycams leading to her August 2026 manslaughter plea deal.", "keywords": ["bodycam", "elevator", "911", "plea"]},
    {"ep": "EP-223", "slug": "James_Jennifer_Crumbley_Proffer_Appeal", "title": "The Unsealed School Proffer Agreements: 2026 Crumbley Parents Appeal Battle", "year": "2021-2026", "tone": "LANDMARK_LEGAL_PRECEDENT", "jurisdiction": "Michigan Court of Appeals / Oakland County", "lead_source": "Dec 2026 Appellate Oral Arguments", "hook": "Historic parental involuntary manslaughter precedent tested over hidden prosecution proffers in Dec 2026.", "keywords": ["appeal", "court", "proffer", "landmark"]},
    {"ep": "EP-224", "slug": "NYPD_Belt_Parkway_Bodycam_2026", "title": "'Stop Shooting!': NYPD Belt Parkway White Van Standoff Bodycam (Dec 2026 Release)", "year": "2026", "tone": "BREAKING_BODYCAM_JUST_HAPPENED", "jurisdiction": "Brooklyn, New York / NYPD FIT", "lead_source": "NYPD Dec 2026 Bodycam & 911 Public Release", "hook": "Brand-new December 2026 BWC showing gridlocked highway ramming, broken glass & 11 shots.", "keywords": ["bodycam", "shooting", "911", "released"]},
    {"ep": "EP-225", "slug": "Connor_Bowman_Colchicine_Poisoning", "title": "The ER Doctor's Google Searches & Gout Pill Plot: State v. Connor Bowman", "year": "2023-2026", "tone": "DEATH_GRIPPING_TRUE_CRIME", "jurisdiction": "Olmsted County, Minnesota", "lead_source": "Minnesota Court of Appeals Indictment Ruling", "hook": "Poison specialist husband allegedly misuses toxicology knowledge in deadly August 2023 poisoning.", "keywords": ["poisoning", "toxicology", "doctor", "indictment"]},

    # EP-226..234 Viral "Crazy Family" / Jaw-Dropping Non-Lethal & Palate-Cleanser Public-Record Cases (Inbox & Live RSS!)
    {"ep": "EP-226", "slug": "Cop_Pulls_Over_Judge_Power_Play", "title": "Cop Pulls Over Judge — And She Uses Her Position on Bodycam: Traffic Stop Breakdown", "year": "2018-2026", "tone": "VIRAL_LIGHTER_ACCOUNTABILITY", "jurisdiction": "Public Bodycam Accountability Archive", "lead_source": "00_Case_Discovery_Inbox/cop_pulls_over_judge_judge_uses_is_position_of_power_to_get_off_q_97bde324283222f2", "hook": "Non-lethal jaw-dropping roadside bodycam showing judicial entitlement meeting dashboard policy.", "keywords": ["bodycam", "judge", "traffic stop", "accountability"]},
    {"ep": "EP-227", "slug": "Pastor_Grilled_By_Judge_Courtroom_Disaster", "title": "'Where Did the Donation Money Go?': Pastor Crumbles Under Court Questioning", "year": "2018-2026", "tone": "VIRAL_CRAZY_COURTROOM", "jurisdiction": "Public Bankruptcy / Civil Court Record", "lead_source": "00_Case_Discovery_Inbox/lol_pastor_fails_miserably_when_interviewed_by_court_about_how_he_0a143393591f597d", "hook": "Jaw-dropping courtroom interrogation clips where sworn testimony unravels spending excuses.", "keywords": ["courtroom", "pastor", "deposition", "viral"]},
    {"ep": "EP-228", "slug": "Family_Estate_2_5M_Probate_Showdown", "title": "Three Years of Care vs. the Family Will: The $2.5M Probate Courtroom War", "year": "2018-2026", "tone": "VIRAL_CRAZY_FAMILY", "jurisdiction": "State Probate & Civil Record", "lead_source": "00_Case_Discovery_Inbox/she_cared_for_him_3_years_he_left_her_2_5m_and_his_family_made_su_0c2634b201b4d547", "hook": "Wild family inheritance fight captured on court hearing video when relatives contest the caregiver's will.", "keywords": ["family drama", "will", "courtroom", "inheritance"]},
    {"ep": "EP-229", "slug": "Undercover_Cops_Pulled_Over_By_Impersonator", "title": "Instant Regret on Dashcam: Fake Cop Pulls Over Real Undercover Detectives", "year": "2018-2026", "tone": "VIRAL_LIGHTER_BODYCAM", "jurisdiction": "Public Bodycam Release", "lead_source": "00_Case_Discovery_Inbox/undercover_cops_pulled_over_by_impersonator_af448c6d37310d75", "hook": "Gripping, lighter-toned caught-on-camera moment when red-and-blue lights flash on the wrong unmarked cruiser.", "keywords": ["impersonator", "dashcam", "undercover", "bodycam"]},
    {"ep": "EP-230", "slug": "TikTok_Prank_6_Felony_Charges_Bodycam", "title": "When 'It's Just a Prank' Meets Six Felony Charges: Mall Bodycam & Court Intake", "year": "2023-2026", "tone": "VIRAL_LIGHTER_ACCOUNTABILITY", "jurisdiction": "Municipal Court & Bodycam Release", "lead_source": "00_Case_Discovery_Inbox/tiktok_prank_gets_man_arrested_on_6_felony_charges_26a5f26fd9ef2460", "hook": "Fast-paced modern internet prank fallout caught completely on store cam, bodycam & bond court.", "keywords": ["tiktok", "prank", "bodycam", "felony"]},
    {"ep": "EP-231", "slug": "Five_Parents_Ditching_Kids_Bodycam", "title": "Locked Car Doors & Casino Parking Lots: Five Shocking Parental Abandonment Bodycams", "year": "2020-2026", "tone": "VIRAL_CRAZY_FAMILY", "jurisdiction": "Multi-Jurisdiction FOIA / Law&Crime", "lead_source": "00_Case_Discovery_Inbox/5_parents_ditching_their_kids_caught_on_bodycam_7de699d234675395", "hook": "Unbelievable family neglect bodycam compilations contrasting excusing interviews with store CCTV.", "keywords": ["bodycam", "parents", "family", "law and crime"]},
    {"ep": "EP-232", "slug": "Justin_Timberlake_Sag_Harbor_DWI_Bodycam", "title": "'This Is Going to Ruin the Tour': The Unsealed Sag Harbor DWI Bodycam Release", "year": "2024-2026", "tone": "VIRAL_LIGHTER_CELEBRITY_BWC", "jurisdiction": "Sag Harbor Village Justice Court, New York", "lead_source": "00_Case_Discovery_Inbox/body_camera_video_of_justin_timberlake_s_2024_dwi_arrest_released_0e31bef109a1dbb7", "hook": "Rookie officer vs pop icon traffic stop bodycam, breathalyzer refusal & FOIA footage release.", "keywords": ["bodycam footage", "dwi", "released", "sag harbor"]},
    {"ep": "EP-233", "slug": "Ben_Franklin_Impersonator_Boston_BWC", "title": "Taxation Without Representation? Boston PD Releases Bodycam of Ben Franklin Arrest", "year": "2026", "tone": "VIRAL_LIGHTER_BREAKING_BWC", "jurisdiction": "Boston Police Department, Massachusetts", "lead_source": "Daily Buzz Google News RSS (Dec 11, 2026)", "hook": "Fresh December 2026 lighter palate-cleanser FOIA release showing colonial-costume confrontation on BWC.", "keywords": ["bodycam footage", "boston", "released", "viral"]},
    {"ep": "EP-234", "slug": "Illinois_Off_Duty_Officer_SWAT_Bodycam", "title": "Shield vs. Perimeter: Newly Released Bodycam of Off-Duty Officer Inside SWAT Standoff", "year": "2025-2026", "tone": "BREAKING_BODYCAM_JUST_HAPPENED", "jurisdiction": "Illinois Police Department FOIA Release", "lead_source": "Daily Buzz Google News RSS (Dec 11, 2026)", "hook": "Brand-new December 2026 bodycam footage release examining blue-line tension during an armed standoff.", "keywords": ["bodycam footage", "officer", "swat", "released"]},
]

DYNAMIC_TRACKS = [
    ("BREAKING_BODYCAM_JUST_HAPPENED", "Fresh Bodycam & FOIA Release Slot (Daily 6AM Buzzword Queue)", ["bodycam", "bodycam footage", "released", "police"]),
    ("VIRAL_CRAZY_FAMILY_DISPUTE", "Viral Crazy-Family / Probate / Wild Domestic Bodycam Slot", ["family", "911", "bodycam", "courtroom"]),
    ("HIGH_STAKES_COURTROOM_SHOCK", "Live Trial, Sentencing & Appellate Bombshell Slot (Law&Crime Feed)", ["court", "trial", "hearing", "sentencing"]),
    ("UNSEALED_INTERROGATION_911", "Newly Unsealed Interrogation & 911 Contradiction Slot", ["interrogation", "911", "footage", "confession"]),
    ("COLD_CASE_DNA_BREAKTHROUGH", "Past-Decade DNA / Genetic Genealogy Breakthrough Slot", ["cold case", "dna", "arrest", "murder"]),
]


def load_trending_keywords() -> List[Dict[str, Any]]:
    tk = LOCAL_LIB / "00_Trackers_And_Blueprints" / "daily_trending_keywords.json"
    if not tk.is_file():
        return []
    try:
        return json.loads(tk.read_text(encoding="utf-8")).get("active_keywords", [])
    except Exception:
        return []


def score_buzzwords(text: str, kws: List[Dict[str, Any]]) -> Dict[str, Any]:
    low = text.lower()
    matched = [k["keyword"] for k in kws if k.get("keyword") and k["keyword"].lower() in low]
    score = sum(int(k.get("score", 10)) for k in kws if k.get("keyword") and k["keyword"].lower() in low)
    return {"buzzword_score": score, "matched_live_buzzwords": matched[:10]}


def copy_clean_directory(src: Path, dst: Path, ignore_func=None) -> int:
    if not src.exists():
        return 0
    count = 0
    skip_names = {".DS_Store", ".git", ".venv", ".venv_bridge", "node_modules", "__pycache__", "Icon\r"}
    for item in src.iterdir():
        if item.name in skip_names:
            continue
        if ignore_func and ignore_func(item):
            continue
        target = dst / item.name
        if item.is_symlink():
            continue
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            count += copy_clean_directory(item, target, ignore_func=ignore_func)
        elif item.is_file():
            dst.mkdir(parents=True, exist_ok=True)
            if not target.exists() or target.stat().st_size != item.stat().st_size:
                shutil.copy2(item, target)
                count += 1
    return count


def build_ep201_300_and_consolidate() -> Dict[str, Any]:
    if not VAULT_ROOT.parent.exists():
        raise RuntimeError(f"5 TB Cloud mount parent missing: {VAULT_ROOT.parent}")
    VAULT_LIB.mkdir(parents=True, exist_ok=True)

    folders = [
        "00_Trackers_And_Blueprints",
        "00_Case_Discovery_Inbox",
        "01_Episodes_Master_EP01-EP100",
        "02_Episodes_Master_EP101-EP200",
        "03_Episodes_Master_EP201-EP300",
        "04_Host_Media_Intros_Outros_And_BRoll",
        "05_Scripts_Assemblers_And_Workflows",
        "06_Renders_Captions_And_Upload_Ready",
        "07_Neon_Case_Tracker_WebApp",
        "08_Diamond_And_CrUsH_3D_Studio",
        "09_Podcast_Episodes_Ready",
        "10_Rumble_Paid_Vault_Unredacted",
    ]
    for fn in folders:
        (VAULT_LIB / fn).mkdir(parents=True, exist_ok=True)

    live_kws = load_trending_keywords()
    now_utc = datetime.now(timezone.utc).isoformat()
    crime_terms = re.compile(
        r"(murder|shoot|arrest|bodycam|dashcam|interrogation|verdict|sentenc|trial|court|killed|stab|"
        r"police|deputy|sheriff|cop|911|dispatcher|abigail|zwerner|richins|schabusiness|dabate|robinson|"
        r"blaise|cold_case|coldcase|auditor|wrongful|drowning|subway|assault|kidnap|child|fatal|homicide|"
        r"autopsy|missing|serial|confession|corrupt|excessive|fleeing|taser|holtzclaw|pastor|impersonator|"
        r"tiktok_prank|cared_for_him|timberlake)",
        re.I,
    )

    # 1. Sync lightweight canonical blueprints & trackers
    copied_trackers = copy_clean_directory(
        LOCAL_LIB / "00_Trackers_And_Blueprints",
        VAULT_LIB / "00_Trackers_And_Blueprints",
        ignore_func=lambda p: p.name.endswith(".before-ep23-20261204-173550"),
    )
    # 2. Sync ONLY crime/justice/viral-accountability leads into consolidated Discovery Inbox (drop noise scrapes)
    copied_inbox = copy_clean_directory(
        LOCAL_LIB / "00_Case_Discovery_Inbox",
        VAULT_LIB / "00_Case_Discovery_Inbox",
        ignore_func=lambda p: p.parent.name == "00_Case_Discovery_Inbox" and p.is_dir() and p.name != "Evidence_Acquisition" and not crime_terms.search(p.name),
    )
    # 3. Sync lightweight scripts/toolkits & neon tracker & podcast manifest & V4 CrUsH-3D upgrades
    copied_scripts = copy_clean_directory(
        LOCAL_LIB / "04_Scripts_Assemblers_And_Workflows",
        VAULT_LIB / "05_Scripts_Assemblers_And_Workflows",
        ignore_func=lambda p: p.name in ("Diamond_Engine", "JiNXdV13Studio_Xcode", "Diamond_Native_Source") or p.name.endswith(".before_v134_20261130.py") or p.name.endswith(".before_outro_fit_20261125.py"),
    )
    copied_neon = copy_clean_directory(LOCAL_LIB / "07_Neon_Case_Tracker_WebApp", VAULT_LIB / "07_Neon_Case_Tracker_WebApp")
    v4_local = Path.home() / "Desktop" / "CrUsH-3d_Voice_Director_V4"
    copied_crush = 0
    if v4_local.is_dir():
        copied_crush = copy_clean_directory(
            v4_local,
            VAULT_LIB / "08_Diamond_And_CrUsH_3D_Studio" / "CrUsH-3d_Voice_Director_V4",
            ignore_func=lambda p: p.name in ("projects", "tools"),
        )

    # Write Studio_Specs + Tools_And_Enhancements manifests
    repo_root = Path(__file__).resolve().parent.parent
    from netflix_studio_engine.plugins.plugin_crush3d_animation_100 import stage_crush3d_vault_pack
    stage_crush3d_vault_pack(VAULT_ROOT)
    blender_vault = VAULT_ROOT / "Tools_And_Enhancements" / "Blender_Plugins_And_Assets"
    toon_plugins = Path.home() / "Desktop" / "animation_app_old_1796960498" / "plugins"
    for bfn in ("render_cinema_shot.py", "batch_mixamo_to_glb.py"):
        src_b = toon_plugins / bfn
        if src_b.is_file():
            shutil.copy2(src_b, blender_vault / bfn)

    # Export studio_env requirements safely if present
    req_tmp = Path("/tmp/studio_env_requirements.txt")
    if req_tmp.is_file():
        (VAULT_ROOT / "Tools_And_Enhancements").mkdir(parents=True, exist_ok=True)
        shutil.copy2(req_tmp, VAULT_ROOT / "Tools_And_Enhancements" / "studio_env_requirements.txt")

    # 4. Build ALL 100 episodes EP-201..EP-300 inside 03_Episodes_Master_EP201-EP300
    ep_root = VAULT_LIB / "03_Episodes_Master_EP201-EP300"
    curated_by_ep = {item["ep"]: item for item in CURATED_201_TO_234}
    slate_rows: List[Dict[str, Any]] = []

    for num in range(201, 301):
        ep_id = f"EP-{num}"
        if ep_id in curated_by_ep:
            entry = dict(curated_by_ep[ep_id])
            slot_type = "CURATED_PAST_10_YEARS"
        else:
            t_idx = (num - 235) % len(DYNAMIC_TRACKS)
            tone, desc, dkws = DYNAMIC_TRACKS[t_idx]
            entry = {
                "ep": ep_id,
                "slug": f"Daily_Buzz_Slot_{tone}",
                "title": f"[{ep_id}] {desc}",
                "year": "2026-LIVE",
                "tone": tone,
                "jurisdiction": "LIVE DAILY BUZZWORD & DOCKET DISCOVERY AT PRODUCTION START",
                "lead_source": "Auto-populated at 6:00 AM via daily_buzz_and_lawandcrime.py + editorial_radar.py",
                "hook": "Reserved fresh slot claimed dynamically from today's breaking bodycam, crazy family/courtroom viral, or unsealed docket leads so zero facts ever go stale.",
                "keywords": dkws,
            }
            slot_type = "DAILY_BUZZ_DYNAMIC_SLOT"

        bz = score_buzzwords(f"{entry['title']} {entry['hook']} {' '.join(entry.get('keywords', []))}", live_kws)
        folder_name = f"{ep_id}_{entry['slug']}"
        ep_dir = ep_root / folder_name
        ep_dir.mkdir(parents=True, exist_ok=True)
        for sub in ("01_RAW_EVIDENCE", "02_LEGAL_AND_DOCKETS", "03_SCRIPTS_AND_VOICE", "04_RENDERS_AND_SHORTS"):
            (ep_dir / sub).mkdir(exist_ok=True)

        plan = {
            "episode_id": ep_id,
            "folder_name": folder_name,
            "slot_type": slot_type,
            "title": entry["title"],
            "year_window": entry["year"],
            "tone_category": entry["tone"],
            "jurisdiction_or_track": entry["jurisdiction"],
            "lead_source": entry["lead_source"],
            "hook_angle": entry["hook"],
            "buzzword_score": bz["buzzword_score"],
            "matched_live_buzzwords": bz["matched_live_buzzwords"],
            "mutable_legal_ttl_sec": 0,
            "requires_live_legal_check_before_production": True,
            "visual_standard": "Clear HUD (blur_radius=0, 12% tint, 30% rim) | 18+ TV-MA | Approved Voices Only (karma/anon/justice)",
            "publication_approved": False,
            "generated_at_utc": now_utc,
        }
        (ep_dir / "episode_plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (ep_dir / "README_PLAN.md").write_text(
            f"# {ep_id} — {entry['title']}\n\n"
            f"- **Slot Type:** `{slot_type}` ({entry['tone']})\n"
            f"- **Year Window:** {entry['year']}\n"
            f"- **Jurisdiction / Track:** {entry['jurisdiction']}\n"
            f"- **Lead Source:** `{entry['lead_source']}`\n"
            f"- **Live Buzzword Score:** `{bz['buzzword_score']}` (Matched: {', '.join(bz['matched_live_buzzwords']) or 'evergreen queue'})\n"
            f"- **Legal Guard (`mutable_legal_ttl_sec: 0`):** Re-verify charges, trial rulings, and appeals live before narration.\n"
            f"- **Subfolders:** `01_RAW_EVIDENCE/` · `02_LEGAL_AND_DOCKETS/` · `03_SCRIPTS_AND_VOICE/` · `04_RENDERS_AND_SHORTS/`\n",
            encoding="utf-8",
        )
        slate_rows.append(plan)

    # Save master CSV + JSON slate
    slate_json = VAULT_LIB / "00_Trackers_And_Blueprints" / "master_episodes_201_300_slate.json"
    slate_csv = VAULT_LIB / "00_Trackers_And_Blueprints" / "master_episodes_201_300_slate.csv"
    slate_json.write_text(json.dumps({"generated_at_utc": now_utc, "total": len(slate_rows), "episodes": slate_rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(slate_csv, "w", newline="", encoding="utf-8") as cf:
        w = csv.DictWriter(cf, fieldnames=["episode_id", "slot_type", "tone_category", "year_window", "buzzword_score", "title", "jurisdiction_or_track", "lead_source", "hook_angle"])
        w.writeheader()
        for r in slate_rows:
            w.writerow({k: r[k] for k in ("episode_id", "slot_type", "tone_category", "year_window", "buzzword_score", "title", "jurisdiction_or_track", "lead_source", "hook_angle")})

    # Write Crystal-Clear 00_MASTER_VAULT_INDEX.md
    (VAULT_LIB / "00_MASTER_VAULT_INDEX.md").write_text(
        f"# JiN-Xd Consolidated 5 TB Production Vault Index\n\n"
        f"Updated: `{now_utc}` | Free Local Reserve Safe | `$0` Cloud Spend Architecture\n\n"
        f"## Where To Grab Anything Instantly\n"
        f"- **`00_Trackers_And_Blueprints/`** — Master trackers (`EP-01..100`, `EP-101..200`, `master_episodes_201_300_slate.csv` & `.json`, live daily buzzwords)\n"
        f"- **`00_Case_Discovery_Inbox/`** — Clean filtered true-crime, bodycam, courtroom & viral family leads (non-crime clutter excluded)\n"
        f"- **`01_Episodes_Master_EP01-EP100/`** — Legacy master seasons index (staged chunked Drive archive)\n"
        f"- **`02_Episodes_Master_EP101-EP200/`** — Season 2 master episodes\n"
        f"- **`03_Episodes_Master_EP201-EP300/`** — All **100 structured episode workspaces (`EP-201`–`EP-300`)** mixing recent 2016-2026 blockbuster investigations, crazy-family/lighter viral bodycams, and daily 6 AM buzzword slots\n"
        f"- **`04_Host_Media_Intros_Outros_And_BRoll/`** — Shared hosts, stings, B-roll\n"
        f"- **`05_Scripts_Assemblers_And_Workflows/`** — Buzzword engine, uploaders, assemblers & scripts\n"
        f"- **`06_Renders_Captions_And_Upload_Ready/`** — Finished renders & upload manifests\n"
        f"- **`07_Neon_Case_Tracker_WebApp/`** — Live public case board code (`jinxd-case-tracker.web.app`)\n"
        f"- **`08_Diamond_And_CrUsH_3D_Studio/`** — Upgraded `CrUsH-3d_Voice_Director_V4` (8 cameras, 7 sets, 8 actions, drag-and-drop & multi-line voice dialogue)\n"
        f"- **`09_Podcast_Episodes_Ready/`** — Single-copy canonical podcast links\n"
        f"- **`10_Rumble_Paid_Vault_Unredacted/`** — Unredacted companion vault\n"
        f"- **`../Tools_And_Enhancements/`** — Top 100 Viewer Retention spec, Top 100 CrUsH-3D Blender 5.3.1 plugins/assets, `studio_env_requirements.txt`, FFmpeg & Colab pipelines\n",
        encoding="utf-8",
    )

    return {
        "status": "CONSOLIDATED_5TB_AND_EP201_300_READY",
        "vault_lib": str(VAULT_LIB),
        "episodes_created": len(slate_rows),
        "curated_named_2016_2026": len(CURATED_201_TO_234),
        "dynamic_daily_buzz_slots": len(slate_rows) - len(CURATED_201_TO_234),
        "files_synced": {
            "trackers": copied_trackers,
            "clean_inbox_leads": copied_inbox,
            "scripts": copied_scripts,
            "neon_tracker": copied_neon,
            "crush3d_v4": copied_crush,
        },
        "slate_csv": str(slate_csv),
        "slate_json": str(slate_json),
    }


if __name__ == "__main__":
    print(json.dumps(build_ep201_300_and_consolidate(), indent=2))
