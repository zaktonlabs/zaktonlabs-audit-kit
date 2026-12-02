You are running one channel audit for the ZaktonLabs Channel Audit Kit. Work without asking questions; nobody is watching this run. Use only the files below: no other audit or analytics tools, no web search.

Audit folder: {FOLDER}

1. Read `kit/checks.md`. Follow it exactly: only its checks, its verdicts and statuses, its evidence rules, and its "Report verdict" rules.
2. Read `{FOLDER}/summary.json` first. Use its numbers (medians, outliers, link types, Shorts linking to long videos, monetization signals, G1 numbers, uploads per week, previous audit). Don't recount them.
3. Read `{FOLDER}/raw.json` for exact quotes (titles, About text, descriptions).
4. If `{FOLDER}/offer_page.json` exists, read it. Member counts, prices and named clients there count as proof of paying customers. A free community is not a paid offer, but its member count shows reach.
5. If `{FOLDER}/inputs.md` exists, read it: the owner's answers, transcripts or YouTube Studio numbers.
6. Look at the images in `{FOLDER}/images/`: `banner.jpg` for E1, the `thumb_<videoId>.jpg` files for C2, `trailer.jpg` for E4. If an image is missing, that check is Not enough data.
7. Monetization signals in summary.json are found by simple text matching. Check each example in context before using it: a word in a story ("brand deal" in a video about email) is not a sponsorship.
8. Write `{FOLDER}/audit.json`, and nothing else. Do not create or edit any other file.

audit.json must be valid JSON with exactly this shape:

```json
{
  "kit_version": "0.3",
  "channel": {"handle": "@x", "name": "...", "subscribers": 0, "videos_fetched": 0, "long_videos": 0, "shorts": 0},
  "audit_date": "YYYY-MM-DD",
  "data_used": {"public": true, "offer_page": false, "answers": false, "transcripts": false, "studio": false},
  "channel_type": "Client channel | Audience channel | Not set up yet",
  "proof": [{"source": "Offer page | inputs.md | About | Description | Comments", "evidence": "..."}],
  "verdict": {"can_bring_clients": "Yes, already does | Set up, not proven | Not yet | No", "summary": "One or two plain sentences."},
  "data_warning": "Plain sentence if B1 is Weak or Fail, else empty string.",
  "top_fixes": [{"check": "A1", "fix": "..."}, {"check": "...", "fix": "..."}, {"check": "...", "fix": "..."}],
  "sections": {
    "A": {"name": "Client potential", "checks": [{"id": "A1", "name": "Offer exists", "verdict": "Fail", "evidence": "...", "fix": "..."}]},
    "B": {"name": "Discovery", "checks": []},
    "C": {"name": "Packaging", "checks": []},
    "D": {"name": "Retention", "checks": []},
    "E": {"name": "Channel setup", "checks": []},
    "F": {"name": "Sustainability", "checks": []},
    "G": {"name": "Monetization", "checks": [{"id": "G1", "name": "Ad revenue (eligibility)", "status": "Likely", "evidence": "..."}, {"id": "G2", "name": "Sponsorships", "status": "In use", "names": ["Higgsfield", "ElevenLabs"], "evidence": "..."}]}
  },
  "g1_verdict": "Likely qualifies | Getting close | Not yet | Can't tell",
  "monetization_suggestions": [{"idea": "...", "evidence": "...", "first_step": "..."}],
  "not_enough_data": ["A7", "..."],
  "unlock_notes": "One short paragraph: which optional data unlocks which checks.",
  "reaudit_date": "YYYY-MM-DD"
}
```

Rules for the file:
- All 33 checks in order: A1–A9, B1–B6, C1–C3, D1–D3, E1–E4, F1–F2 (each with id, name as in checks.md, verdict, evidence, fix), then G1–G6 (each with id, name, status, evidence; no verdict, no fix).
- G2–G6 also have `names`: the sponsors, affiliate partners, products, communities, sites or services found, as short names a person would say ("HeyGen", "aifilmmaker.academy", "Skool: RoboNuggets"). For a link, use its site name ("delightfuldesign.eo.page"), never a generic word like "Newsletter". Most-used first, at most 8. Empty list if none.
- G2–G6 `evidence` is tidy and short: at most 2 sentences. Give the count first ("Named sponsors in 45 descriptions."), then one exact quote with its video title. No URLs or tracking codes (the names column covers them), no long lists of names.
- `fix` is required for every Weak or Fail in A–F, and an empty string otherwise. If a check's fix is one of the top fixes, write "See top fix N."
- `channel_type`, `proof` and `verdict.can_bring_clients` follow the "Report verdict" rules at the end of checks.md. `proof` is an empty list if there is none.
- `monetization_suggestions`: 0 to 3 items, each tied to this channel's own data.
- `data_used.offer_page` is true if offer_page.json had at least one page read successfully.
- Never write a revenue or earnings figure anywhere.
- Count long videos and Shorts from summary.json. `audit_date` is today's date. `reaudit_date` is about 6 weeks later.
- Write in plain English: short sentences, no jargon, no generic advice.

When audit.json is written, reply with one line: DONE.
