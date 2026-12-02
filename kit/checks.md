# Audit checks (v0.1)

The rules every audit follows. Claude uses only these checks and these verdicts.

## Verdicts
| Verdict | Meaning |
|---|---|
| **Pass** | Meets the rule. |
| **Weak** | Partly meets it, or meets it on some videos only. |
| **Fail** | Clearly does not meet it. |
| **Not enough data** | The data needed is missing (optional data not supplied, or too few videos). Never guess. |

## Evidence rules (apply to every check)
1. Every verdict cites the channel's own data: a number, a title, a quote, or a date.
2. Quote titles and text exactly. Round numbers only when saying "about".
3. Each Fail or Weak gets one **fix**: a specific action the owner can do this week, written as an instruction ("Add a link to … in the first line of every long video's description").
4. No generic advice. If a fix would fit any channel, rewrite it to fit this one.
5. "Long video" = over 3 minutes. "Short" = 3 minutes or less (estimated from length).

## Inputs
- **raw.json** (always): channel details and up to 50 recent videos.
- **Answers** (optional): offer, ideal client, enquiry tracking, outreach use, available hours.
- **Transcripts** (optional): pasted for the top 2–3 long videos.
- **Studio** (optional): CTR, retention, traffic sources.

Where a check needs optional data that isn't supplied, the verdict is **Not enough data** and the note says how to unlock it.

---

## A. Client potential (scored first)

**A1 Offer exists.** Is there a paid service or product the channel leads to?
- Pass: offer named in Answers, or clearly stated in About or descriptions (service, booking, product, pricing page).
- Weak: hinted ("work with me") without saying what it is.
- Fail: no offer anywhere.

**A2 Specific buyer.** Does the channel say who it's for and what problem it solves?
- Pass: About names a buyer type and a problem ("for finance managers who …").
- Weak: names a topic or a broad audience only.
- Fail: neither.

**A3 Buy-intent topics.** Do the videos answer questions a buyer asks before hiring someone like the owner?
- Judge from long-video titles (and transcripts if supplied). Count how many long videos are buyer questions ("how to choose…", "mistakes when…", "what it costs to…") vs news or general interest.
- Pass: half or more of long videos. Weak: at least one. Fail: none.
- If there is no offer (A1 Fail), judge against the buyer the owner says they want, or say the check can't be judged without an offer.

**A4 Path to enquiry.** Does every long video give a clear next step toward the owner?
- Check each long video's description: a link or instruction in the first 3 lines pointing to the offer, a booking page, or a lead magnet. With transcripts, also check for a spoken call to action.
- Pass: all long videos. Weak: some. Fail: none. (Asking for subscribe or comments doesn't count.)

**A5 Proof of expertise.** Are credentials, results or case studies shown?
- Look in About and descriptions for experience, results, clients, credentials.
- Pass: clear proof. Weak: vague claims. Fail: none.

**A6 Long-form carries the offer.** Do long videos do the selling, with Shorts pointing to them?
- Compare long vs Short counts and views. Check whether Shorts' descriptions or titles point to a long video.
- Pass: long videos carry the call to action, and Shorts link to long videos. Weak: one of these. Fail: neither.

**A7 Buyers use YouTube.** Do the target buyers search YouTube for this topic?
- v0.1: Not enough data unless the owner supplies keyword evidence. (Search-demand method still to be chosen.)

**A8 Feeds outreach.** Are videos used in direct conversations (DMs, email, LinkedIn)?
- From Answers only. Otherwise Not enough data.

**A9 Enquiry tracking.** Does the owner know which videos bring enquiries?
- From Answers only. Otherwise Not enough data.

## B. Discovery: why isn't YouTube showing it?

**B1 Enough data to judge.** Are there enough uploads and time to read patterns?
- Pass: 10+ long videos and channel older than 90 days. Weak: 5–9 long videos, or under 90 days. Fail: under 5 long videos.
- Always state this plainly at the top of the report when Weak or Fail.

**B2 Search vs home feed.** Does the traffic mix fit the strategy?
- From Studio traffic sources only. Experts usually need YouTube search. Otherwise Not enough data.

**B3 Searched name leads the title.** Do titles start with something people search (a company, place, product, problem)?
- Count long-video titles whose first 3 words contain a searchable name or problem.
- Pass: most. Weak: some. Fail: few or none.

**B4 Clear niche signal.** Are topics consistent enough for YouTube to know who to show them to?
- Group long-video topics. Pass: one clear theme. Weak: one theme with drift. Fail: scattered.

**B5 Views over time.** Look beyond launch: compare views against age.
- Report views per day since upload for each long video. Flag any video still gaining well after a week (a "late riser").

**B6 Outliers.** Which videos beat the channel's typical video, and what do they share?
- Outlier = views ≥ 3× the median of the same type (long or Short).
- Name the outliers and the common pattern (topic, title style, length, date). If none, say so.

## C. Packaging

**C1 Title promise.** Does each title give the target buyer a clear benefit or curiosity hook?
- Pass: most titles. Weak: some. Fail: few. Quote the best and worst title.

**C2 Thumbnail adds to title.** Does thumbnail text add something rather than repeat the title?
- Needs the thumbnail images. View them; if they can't be viewed, Not enough data.

**C3 Click-through rate.** From Studio only. Under ~2% is a warning. Otherwise Not enough data.

## D. Retention

**D1 Promise within 15 seconds.** From transcripts: does the opening say what the viewer will get? Otherwise Not enough data.

**D2 Retention curve.** From Studio only: where do viewers leave? Otherwise Not enough data.

**D3 Names the next video.** From transcripts: does the ending point to a specific next video? Otherwise Not enough data.
- Public fallback: if descriptions link to a specific next video, mark Weak (link only, not spoken).

## E. Channel setup

**E1 Banner states the promise.** View the banner image. Pass: says who it's for and what they get. Weak: topic only. Fail: no banner or no text.

**E2 About section.** Pass: has promise, buyer, offer and contact. Weak: some. Fail: none or missing.

**E3 Links.** Does the About text or channel give a link to the offer or a lead magnet?
- The API doesn't return channel header links; check About text and descriptions for URLs. Note this limit.

**E4 Trailer or featured video.** Pass: a trailer is set and it's a client-winning video. Weak: set but off-offer. Fail: none set.

## F. Sustainability

**F1 Rhythm the owner can keep.** Report the upload rhythm (uploads per week over the last 8 weeks). Compare with available hours from Answers if supplied; otherwise report the rhythm and mark Not enough data for the "can keep" part.

**F2 Format fits the owner.** From Answers only (on-camera, voiceover, screen recording). Otherwise Not enough data.

---

## Report verdict (top of report)
- **Can this channel bring clients today?** Yes / Not yet / No.
  - Yes: A1, A2 and A4 all Pass.
  - Not yet: A1 Pass or Weak, but A2 or A4 not Pass.
  - No: A1 Fail.
- **Top 3 fixes:** the three Fail/Weak fixes that would most improve client potential, ordered A before B–F.
