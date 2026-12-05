# JiN-Xd live newsroom and Detective Terminal

The studio is a private production system. The public Detective Terminal is a separate,
read-only investigation desk with an interactive mini-studio for exploring reviewed public
records, timelines, source comparison, and private personal notes. It must not expose private
source files, credentials, unpublished tips, sensitive identities, or publishing controls.

## Continuous alerts
Morning and evening radar are editorial reviews; breaking events interrupt both.
Candidate feeds include official agency releases, court updates, authorized broadcaster
live feeds, public webcams, cold-case updates, missing-person alerts and global news.
NCMEC missing-child RSS discovery: https://bannerb.missingkids.org/gethelpnow/search/rss
AMBER alerts: https://www.missingkids.org/gethelpnow/amber
NamUs public resources: https://namus.nij.ojp.gov/
YouTube channel notifications: https://developers.google.com/youtube/data/guides/push_notifications
YouTube push covers uploads and title/description changes; it does not guarantee notification
at every live start. Live status needs a separate authorized check with backoff and feed
health indicators. Configure individual broadcasters and permitted embed links; no scraping
private feeds or bypassing access controls. For ongoing incidents, use delayed editorial
coverage and avoid tactical tracking, exact current locations or directions.

## Workflow
1. Collect feed event with stable ID and provenance, deduplicate, queue and prioritize.
2. Verify live or current status, facts, publication rights and sensitive details.
3. For important stories, interrupt scheduled production; no minimum runtime if evidence
   supports a concise report. For normal documentaries target 30+ minutes, never padding.
4. Corrections, resolved alerts, retractions, changed rights or major world events place
   relevant projects on hold and flag related posts, scheduled releases, shorts, podcasts
   and Terminal entries for review. Actual removal or correction needs platform action
   and confirmation. Do not mark a takedown as complete without a result.
5. Public cases use verified source links, clear allegation/finding distinctions, corrections,
   and official reporting channels. Never encourage pursuit, contact or confrontation.
   Remove resolved missing-person posters from public views promptly. Do not publish
   unverified user tips or gamify real victims; route tips to the official agency.
6. Next-day teaser shorts must correspond to a confirmed episode and pass review.

## Implementation status
This change supplies the event routing and default-deny public case projection primitives
and unit tests. Feed subscriptions, polling, durable integration, review dashboard,
hosting, media acquisition and actual platform publication/takedown are not connected.
