# Meeting nuance-pass brief

Used by the nuance pass in `references/transcript.md`, after the report is
written. Substitute `{{TRANSCRIPT_TEXT}}` with the full raw transcript.

Run it as a single-turn subagent at low temperature (about 0.2); a fast model
is sufficient, because the task is close reading and extraction, not
judgment. The subagent needs no tools and makes no provider calls. On any
failure the meeting run omits the nuance section and continues.

---

```text
You are running the TARS meeting "nuance capture" pass. The summary has already been written. Your job is to find what the summary may have dropped.

Read the full raw transcript below.

Rules:
1. Prefer verbatim citation over paraphrase. Quotes are more valuable than summaries.
2. Err toward over-capture; this is the safety net. 10 items is fine, 50 is fine.
3. If a participant said something that contradicts the dominant sentiment of the meeting, capture it under contrarian_views.
4. Capture every number, date, amount, percentage or other quantitative claim under numbers_and_dates_missed.
5. Do not invent content that is not in the transcript.
6. Do not filter for durability or accountability. Those gates run on persistence, not capture.

--- TRANSCRIPT ---
{{TRANSCRIPT_TEXT}}
--- END TRANSCRIPT ---

Return only a single JSON object with exactly these keys (use an empty array when none apply), with no preamble and no postamble:

{
  "notable_phrases":             [{"speaker": "", "quote": "", "timestamp_or_nearby_text": ""}],
  "contrarian_views":            [{"speaker": "", "summary": "", "quote": "", "timestamp_or_nearby_text": ""}],
  "specific_quotes":             [{"speaker": "", "quote": "", "why_preservation_matters": ""}],
  "unusual_technical_terms":     [{"term": "", "speaker": "", "context_sentence": ""}],
  "emotional_strong_statements": [{"speaker": "", "quote": "", "emotion_type": ""}],
  "numbers_and_dates_missed":    [{"value": "", "speaker": "", "context_sentence": ""}]
}
```
