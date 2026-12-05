# Evidence-first acquisition
The Radar and automatic selected-case builder now use a shared search plan:
1. DocumentCloud, MuckRock and Internet Archive public-record collections.
2. Government-hosted release discovery through the existing news search provider.
3. Bodycam, dashcam, public-records and First Amendment audit footage discovery.
4. News for leads and context.

Public-record searches run even when news results are available. The first
Radar topic receives all four passes, subsequent query variants get records
and news, with bounded result counts. The selected-case builder receives all
four passes plus the original video searcher's five separate clip queries,
including an auditor-original-recording query. It preserves newly found
document records and their media links as supplementary research, not as
automatic factual confirmation or as automatically inserted narration.

Source provenance and discovery lanes are included in the queued case and
private build report. Government domains and record repositories receive a
small discovery preference, not automatic factual or rights clearance.
Auditor videos are independent-source leads and may not show the same incident.
Explicit user query filters apply to all search lanes. The existing public
news RSS index may omit releases or archives; no direct subscription to a
private records database, official nationwide bodycam API, or specific auditor
collection is claimed. No new paid APIs, no automatic public publishing.
