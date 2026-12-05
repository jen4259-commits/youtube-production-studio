# Search syntax
Radar supports implicit AND, uppercase AND/OR/NOT, parenthesized groups,
explicit quotes, minus exclusions, site:, filetype:, intitle:, inurl:,
after:YYYY-MM-DD (inclusive) and before:YYYY-MM-DD (exclusive). The top bar
accepts a comma-separated list or a single query. A single query becomes the
preferred topic if the optional field is blank. Named searches remain unquoted unless explicitly quoted by the producer.
Topic expansion recognizes city aliases and common event terminology.

These are Google-style query semantics, not a Google Search API subscription.
The current news provider is Bing public RSS; its coverage and interpretation
of advanced operators are not guaranteed. Explicit conditions are additionally
checked against actual retrieved records, not assumed from a generated headline.
Explicit date ranges override the local default 14-day RSS cutoff but do not
guarantee access to older news. Unknown dates do not satisfy positive date
filters. Queries containing operators do not silently substitute unrelated
stories. No additional paid services or public publishing are enabled.

When an explicit query has no accepted news results, document and archive registries are searched using positive terms. The original Boolean filters remain mandatory for all retrieved fallback records. This is best-effort coverage, not a guarantee of access to every record.
