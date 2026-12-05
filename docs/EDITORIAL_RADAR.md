# Editorial radar and daily release policy

- Morning and evening scans in America/Chicago. Proposed defaults 7 AM and 6 PM, configurable; no scheduler is enabled by this commit.
- Discover current news by keywords; separate distinct cases and rank up to three by retrieved material and diversity of source hosts. A preferred case is a small ranking boost, never a substitute for evidence. Source count is not corroboration or actual trend traffic.
- Compare case identifiers against the Tracker before allocating a new episode. The CLI supports a supplied list of existing titles; live Tracker deduplication remains pending.
- Produce 30+ minutes for a substantive full documentary when the evidence supports it. An urgent public-interest story can be any justified length after source and editorial review. If useful, separate short reports can be combined with clearly marked story transitions. Never stretch footage or invent facts to meet a runtime.
- Each day, prepare Shorts from the confirmed next-day lead documentary: truthful excerpts, context, captions and a clear next-day invitation only when the release is actually scheduled. If not confirmed, do not promise a premiere. Every video still requires applicable rights, safety, accuracy and release checks.
- The radar writes a ranked research slate; it does not render, automatically approve urgency, upload, publish or create a scheduled release. Production integration and actual scheduling are separate work.

Run from repository root with the existing virtual environment and local Ollama:

    OLLAMA_MODEL=qwen3:1.7b OLLAMA_NUM_CTX=8192 python editorial_radar.py --prefer "Warren Sapp"

Use --keywords followed by quoted terms to override defaults. Results are in radar/slate_*.json.
