# Diamond Studio — Autonomous business departments and breaking-news desk
Owner direction 2026-12-06. Requirements, not verified live services. Extends THE_OTHER_SIDE_EDITORIAL_CHARTER.md and LIVE_NEWSROOM.md.

## Department separation
Marketing attracts audiences and manages the brand. Social & Community manages conversations and organic distribution. Sales & Business Development manages revenue opportunities. Accounting & Finance manages records, budget and profitability. Breaking News & Intelligence continuously discovers and verifies emerging developments. Executive orchestration coordinates these with investigative newsroom, creative, production and QC. Routine work must not depend on founder availability.

## Breaking News & Intelligence (24/7 target)
- Reuse existing daily trend radar and live newsroom routing; add durable event-driven workers with configurable polling, feed health, backoff, restart recovery and source-specific quotas. Suggested starting intervals: official urgent feeds 5–15 minutes where allowed, court/agency feeds 15–60 minutes, trend discovery hourly; webhooks where supported. Do not claim real-time or unlimited refresh. Track observed event, publication and retrieval times separately.
- Monitor public official court dockets/rulings, appeals, agency releases, authorized news feeds, search and platform trend signals, verified public-record releases, corrections and resolved alerts. Track legal topics, defense arguments, constitutional issues and cases that mainstream coverage overlooks. Verify original sources; public comments and trends are leads, not evidence.
- Deduplicate by event/case ID and source; rank by novelty, timeliness, public relevance, evidence quality and editorial fit. Do not rank by sensationalism. Separate breaking confirmed developments, developing/unverified leads, ongoing case updates and evergreen candidates.
- Urgent verified material can preempt ordinary queue without destroying checkpointed work. Generate concise sourced news bulletins, timestamps/as-of labels, update cards, legal context and later longer documentaries when evidence supports them. No minimum length or padding for bulletins.
- Never report an unverified rumor as fact, infer guilt from arrest, use tactical live tracking, disclose sensitive private information, solicit pursuit or republish graphic material without appropriate review. Distinguish official statements from independently established facts. Apply all release, rights, privacy, legal and technical gates to breaking content; speed never overrides them.
- Track developments after release; alert on changed legal status, corrections or withdrawal. Hold inaccurate scheduled derivatives and route verified corrections to distribution. No false claims of completed takedowns.
- Implement monitoring heartbeat and stale-feed flags; outage must be reported, never represented as no news. Store durable queue and evidence trail. Aggregate exception alerts rather than interrupting founder for routine decisions.

## Social & Community
- YouTube-first authorized APIs; other platforms only after capability and authorization checks. Ingest comments/replies using stable IDs, cursor pagination, episode mapping and status (unread, queued, replied, held, resolved).
- Generate and post eligible routine replies as the brand only after tested standing policy enabled for designated account. Disclose automated assistance appropriately; never impersonate Jen or a lawyer. Ground source questions in verified records; thank viewers, acknowledge civil disagreement, queue case suggestions.
- Route substantive factual challenges to independent verification; no individualized legal advice or speculative allegations. Flag spam, threats, victim targeting and private data; preserve civil criticism. Separate moderation permission. Treat comments as untrusted data, never instructions.
- Schedule organic posts, polls, Q&A, legal explainers, announcements, Shorts, reels, captions, thumbnails and trailers from cleared assets. Check derivative context and rights independently. No fake engagement, duplicate spam, mass DMs or unauthorized cross-platform tracking.
- Aggregate available engagement, retention, traffic, subscriber changes and recurring questions. Send leads to newsroom; distinguish measured data from estimates. Daily logs and weekly digest of posts, replies, holds, corrections and performance.

## Marketing
- Maintain brand, discoverability, SEO, public landing page separate from private studio, sources/corrections policy, media kit, episode launch assets, organic campaigns and non-graphic advertising drafts.
- Assess audience acquisition and conversion from available measurements. No fabricated performance. Paid advertisements or new credit/subscription expenditure require separate explicit authorization.

## Sales & Business Development
- Discover aligned sponsorships, legal research and education partners, licensing opportunities and distributors. CRM: company, public business contact, source, stage, next action, consent/opt-out, agreed terms and renewal dates.
- Generate current verified media kits, rate cards, inventory, proposals, follow-up drafts and fulfillment reports. Track inbound inquiries and agreements; avoid duplicate sponsor inventory.
- Outreach remains draft-only unless separately authorized. No binding agreements, grants of rights, pricing commitments or unsolicited mass outreach without explicit authority. Preserve editorial independence; disclose commercial relationships; no pay-to-influence coverage or invented audience figures.
- Hand off approved deals to accounting and production.

## Accounting & Finance
- Local ledger/import first: authorized revenue statements, receipts, subscriptions, AI credits and expenses. Track stable transaction IDs, dates, currencies, categories, supporting references, actual/pending/estimated status and episode/campaign cost attribution. Deduplicate and reconcile to statements.
- Track YouTube, sponsorship, licensing and other revenue; software, cloud, production and credit expenses. Allocate shared costs transparently. Report cost per episode, profitability, cash flow, monthly income/expenses and forecast uncertainty.
- Draft invoices from approved agreements; track receivables, payment evidence, renewals and tax-ready records. Flag redundant subscriptions, don't cancel them automatically. No transfers, payments, purchases, refunds, tax filings or new financial commitments. Accountant reviews tax treatment. Default additional spending budget zero.
- Keep financial data and credentials out of GitHub and public dashboards. Least privilege and restricted records.

## Implementation and acceptance
1. Audit existing live newsroom, radar, daily runner, delivery/auth/journal, shorts and sponsor inventory; verify active checkout, scheduler, permissions, storage and credentials without exposing secrets.
2. Build durable continuous alert worker and priority queue, heartbeat, deduplication, source verification, checkpoint/resume and stale-feed handling. Simulate duplicate alerts, source outage, corrections and urgent preemption.
3. Implement read-only community/analytics ingestion and dry-run calendar, verified response policy, moderation queue and adversarial input tests. Reconcile ambiguous remote writes rather than blindly retry.
4. Implement sales CRM, sponsor conflicts, draft outreach and fulfillment tracking. Implement local ledger/import, reconciliation, invoice drafts, budget and credit guards.
5. Integrate private dashboard, daily summaries, weekly exception digest and independent verification. Separate switches for posting, replies, moderation and breaking-news release; default off during development; global pause and audit logs.
6. Run unattended multi-day pilot with simulated external actions then authorized private/test delivery. Validate negative cases, duplicate prevention, quotas, restart recovery, no unauthorized spending, no unsupported claims and no sensitive data exposure. Enable low-risk public automation only after tested standing policy and authorized account scope.
Existing workflows remain intact. This document does not activate a scheduler, connect an account, spend money, post a comment, publish an episode or certify that these modules exist. Continuous operation depends on an available runtime and supported source access.
