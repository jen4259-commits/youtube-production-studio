# Staged local documentary drafting
Radar case research uses eight separate, bounded editorial passes. Every accepted scene must cite exact
source aliases from retrieved records. Actual word count at 145 words/minute estimates script runtime
rather than trusting model-supplied scene durations. This is not verified factual accuracy or measured
TTS runtime; human review remains necessary. Missing or failed sections are reported, successful sections
are retained, duplicate exact dialogue is discarded. Each pass has its own visible status. For small-model
context bounds, up to four sources and excerpted text per source are supplied; additional records can still
be retained in the source ledger, but are not automatically evaluated. The system does not pad to 30 minutes
or automatically merge distinct incidents. Launch app.py --project /path/to/project to reopen a case.
