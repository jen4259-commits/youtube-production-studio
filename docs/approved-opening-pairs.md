# Approved opening pairs

Place `opening_pairs.json` in the existing HOST_MEDIA directory. Paths are relative to that directory and can include subfolders. Review both takes together for dialogue continuity, lip sync, natural handoff and matching visual/audio quality before setting approved to true.

Example (illustrative names only; not verified files):

```json
{"pairs":[
  {"id":"side-desk","approved":false,"karma_intro":"side-desk.mp4","justice_handoff":"justice-reply.mp4"}
]}
```

The selected pair plays Karma directly into Justice without an intervening clip. Set project case_info.opening_pair_id to select a particular approved pair; otherwise approved pairs rotate by episode number. If no manifest is installed, existing canonical filenames remain the fallback. Missing, unapproved, and out-of-library paths are not guessed or silently substituted.

An approved pair must be verified by viewing the actual clips. This manifest does not itself generate or validate lip sync.
