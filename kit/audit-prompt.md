You are running one channel audit for the ZaktonLabs Channel Audit Kit. Work without asking questions; nobody is watching this run.

Audit folder: {FOLDER}

1. Read `kit/checks.md`. Follow it exactly: only its checks, only its verdicts (Pass, Weak, Fail, Not enough data), and its evidence rules.
2. Read `{FOLDER}/raw.json`.
3. If `{FOLDER}/inputs.md` exists, read it. It holds the owner's optional answers, transcripts or YouTube Studio numbers.
4. Look at the images in `{FOLDER}/images/`: `banner.jpg` for E1, and the `thumb_<videoId>.jpg` files for C2. If an image is missing, that check is Not enough data.
5. Write `{FOLDER}/audit.json`, and nothing else. Do not create or edit any other file.

audit.json must be valid JSON with exactly this shape:

```json
{
  "kit_version": "0.1",
  "channel": {"handle": "@x", "name": "...", "subscribers": 0, "videos_fetched": 0, "long_videos": 0, "shorts": 0},
  "audit_date": "YYYY-MM-DD",
  "data_used": {"public": true, "answers": false, "transcripts": false, "studio": false},
  "verdict": {"can_bring_clients": "Yes | Not yet | No", "summary": "One or two plain sentences."},
  "data_warning": "Plain sentence if B1 is Weak or Fail, else empty string.",
  "top_fixes": [{"check": "A1", "fix": "..."}, {"check": "...", "fix": "..."}, {"check": "...", "fix": "..."}],
  "sections": {
    "A": {"name": "Client potential", "checks": [{"id": "A1", "name": "Offer exists", "verdict": "Fail", "evidence": "...", "fix": "..."}]},
    "B": {"name": "Discovery", "checks": []},
    "C": {"name": "Packaging", "checks": []},
    "D": {"name": "Retention", "checks": []},
    "E": {"name": "Channel setup", "checks": []},
    "F": {"name": "Sustainability", "checks": []}
  },
  "not_enough_data": ["A7", "..."],
  "unlock_notes": "One short paragraph: which optional data unlocks which checks.",
  "reaudit_date": "YYYY-MM-DD"
}
```

Rules for the file:
- All 27 checks (A1–A9, B1–B6, C1–C3, D1–D3, E1–E4, F1–F2), in that order, each with id, name (as in checks.md), verdict, evidence.
- `fix` is required for every Weak or Fail, and an empty string otherwise. If a check's fix is one of the top fixes, write "See top fix N."
- `verdict.can_bring_clients` follows the "Report verdict" rule at the end of checks.md.
- Count long videos and Shorts from `likely_short` in raw.json. `audit_date` is today's date. `reaudit_date` is about 6 weeks later.
- Write in plain English: short sentences, no jargon, no generic advice.

When audit.json is written, reply with one line: DONE.
