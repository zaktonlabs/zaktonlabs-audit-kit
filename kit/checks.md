# Audit checks (v0.2)

The rules every audit follows. Claude uses only these checks and these verdicts.

## Verdicts
Sections A–F use these verdicts:

| Verdict | Meaning |
|---|---|
| **Pass** | Meets the rule. |
| **Weak** | Partly meets it, or meets it on some videos only. |
| **Fail** | Clearly does not meet it. |
| **Not enough data** | The data needed is missing (optional data not supplied, or too few videos). Never guess. |

Section G (Monetization) uses a status instead: **In use / Likely / Not seen / Can't tell**. "Not seen" never means "not there": public data can miss things.

## Evidence rules (apply to every check)
1. Every verdict cites the channel's own data: a number, a title, a quote, or a date.
2. Quote titles and text exactly. Round numbers only when saying "about".
3. Each Fail or Weak gets one **fix**: a specific action the owner can do this week, written as an instruction ("Add a link to … in the first line of every long video's description").
4. No generic advice. If a fix would fit any channel, rewrite it to fit this one.
5. "Long video" = over 3 minutes. "Short" = 3 minutes or less (estimated from length).
6. **Clients** means any paying buyer: someone who books a service, buys a product, or joins a paid community. Write "clients or customers" where it reads better.
7. Never estimate anyone's revenue or earnings. State facts only ("1,595 members, $97/month listed").
8. Use the numbers in `summary.json` (medians, outliers, link counts, phrase hits). Don't recount them by hand.

## Inputs
- **raw.json** (always): channel details and up to 50 recent videos.
- **summary.json** (always): numbers worked out from raw.json by `summarise.py`.
- **offer_page.json** (when found): member count, price and visible text from the channel's main offer page.
- **images/** (when found): banner and long-video thumbnails.
- **inputs.md** (optional): the owner's answers (offer, ideal client, enquiry tracking, outreach, hours), transcripts, YouTube Studio numbers.

Where a check needs optional data that isn't supplied, the verdict is **Not enough data** and the note says how to unlock it.

---

## A. Client potential (scored first)

**A1 Offer exists.** Is there a paid service, product or community the channel leads to?
- Pass: offer named in inputs.md, or clearly stated in About, descriptions or the offer page (service, booking, product, course, paid community, pricing page).
- Weak: hints at paid work for viewers without saying what it is ("work with me", "hire me", "my services", "book a call").
- Fail: no offer anywhere. A bare contact or "for inquiries" email is **not** an offer: it usually means sponsors or press. Mark A1 Fail and note the email under G2.

**A2 Specific buyer.** Does the channel say who it's for and what problem it solves?
- Pass: About names a buyer type and a problem ("for finance managers who …").
- Weak: names an audience but no problem, or a very broad audience ("anyone curious about AI").
- Fail: names only a topic, or nothing.

**A3 Buy-intent topics.** Do the videos answer questions a buyer asks before paying someone like the owner?
- Always count how many long-video titles (and transcripts, if supplied) are buyer questions ("how to choose…", "mistakes when…", "what it costs to…", "how I'd make my first…") versus news or general interest. Give the count.
- Pass: half or more of long videos. Weak: at least one. Fail: none.
- If there is no offer (A1 Fail), judge against the buyer the owner says they want, or the most likely buyer for the topic, and add a note that there is no offer yet. Never Not enough data just because there is no offer.

**A4 Path to enquiry.** Does every long video give a clear next step toward the owner?
- Check each long video's description (`summary.json` → first 3 lines and link types): a link or instruction in the first 3 lines pointing to the offer, a booking page or a lead magnet. With transcripts, also check for a spoken call to action.
- Pass: all long videos. Weak: some. Fail: none. (Asking for subscribe or comments doesn't count.)

**A5 Proof of expertise or results.** Are credentials, results, customers or case studies shown?
- Look in About, descriptions and the offer page. Public numbers about customers count as proof (member counts, named clients, case studies with numbers).
- Pass: clear proof. Weak: vague claims ("years of experience"). Fail: none.

**A6 Long-form carries the offer.** Do long videos do the selling, with Shorts pointing to them?
- Pass: long videos carry the call to action **and** most Shorts link to a long video (`summary.json` → shorts_linking_long).
- Weak: only one of the two. Fail: neither.

**A7 Buyers use YouTube.** Do the target buyers search YouTube for this topic?
- v0.2: Not enough data unless the owner supplies keyword evidence. (Search-demand method still to be chosen.)

**A8 Feeds outreach.** Are videos used in direct conversations (DMs, email, LinkedIn)?
- From inputs.md only. Otherwise Not enough data.

**A9 Enquiry tracking.** Does the owner know which videos bring enquiries?
- From inputs.md only. Otherwise Not enough data.

## B. Discovery: why isn't YouTube showing it?

**B1 Enough data to judge.** Are there enough uploads and time to read patterns?
- Pass: 10+ long videos and channel older than 90 days. Weak: 5–9 long videos, or under 90 days. Fail: under 5 long videos.
- Always state this plainly at the top of the report (`data_warning`) when Weak or Fail.

**B2 Search vs home feed.** Does the traffic mix fit the strategy?
- From Studio traffic sources only. Experts usually need YouTube search. Otherwise Not enough data.

**B3 Searched name leads the title.** Do titles start with something people search (a company, place, product, problem)?
- Count long-video titles whose first 3 words contain a searchable name or problem.
- Pass: most. Weak: some. Fail: few or none.

**B4 Clear niche signal.** Are topics consistent enough for YouTube to know who to show them to?
- Group long-video topics. Pass: one clear theme. Weak: one theme with drift. Fail: scattered.

**B5 Views over time.** Look beyond launch: compare views against age.
- Report views per day since upload for each long video (`summary.json`).
- If `summary.json` has a `previous` comparison, name videos that gained the most since the last audit ("late risers"). Otherwise say this is the first audit, so late risers show from the next one.

**B6 Outliers.** Which videos beat the channel's typical video, and what do they share?
- Outlier = views ≥ 3× the median of the same type (long or Short), as listed in `summary.json`.
- Name the outliers and the common pattern (topic, title style, length, date). If none, say so.

## C. Packaging

**C1 Title promise.** Does each title give the current audience a clear benefit or curiosity hook?
- Judge the hook for the audience the channel has now; buyer fit is A3's job.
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

**E1 Banner states the promise.** View the banner image.
- Pass: says who it's for and what they get. Weak: says the topic. Fail: only the channel name, no text, or no banner.

**E2 About section.** Pass: has promise, buyer, offer and contact. Weak: some. Fail: none or missing.

**E3 Links.** Does the About text or channel give a link to the offer or a lead magnet?
- The API doesn't return channel header links; check About text and descriptions for URLs. Note this limit.

**E4 Trailer or featured video.** Pass: a trailer is set and it's a client-winning video. Weak: set but off-offer. Fail: none set.
- Judge it from `raw.json` → channel.trailer (title, description, length, views, date) and `images/trailer.jpg`. Does it say who the channel is for and point to the offer? Not enough data only if a trailer is set but its details couldn't be fetched (for example, it's private).

## F. Sustainability

**F1 Rhythm the owner can keep.** Report the upload rhythm (uploads per week over the last 8 weeks). Compare with available hours from inputs.md if supplied; otherwise report the rhythm and mark Not enough data for the "can keep" part.

**F2 Format fits the owner.** From inputs.md only (on-camera, voiceover, screen recording). Otherwise Not enough data.

## G. Monetization: how it earns now

Status for each: **In use** (clear evidence), **Likely** (signs, not proof), **Not seen**, **Can't tell** (public data can't show it). Quote the evidence and name the video it came from. Use `summary.json` → monetization signals.

**G1 Ad revenue (eligibility).** Does the channel qualify for YouTube ad revenue?
- YouTube's entry thresholds (checked 2 Dec 2026 on support.google.com/youtube/answer/72851 and /12843009). Use the ones in `summary.json` → g1.thresholds; they follow the audit date:
  - **Before 1 Feb 2027:** 1,000 subscribers **and** 4,000 watch hours from long videos in the last 12 months, **or** 1,000 subscribers **and** 10 million Shorts views in the last 90 days.
  - **From 1 Feb 2027:** 1,000 subscribers **and** 8,000 watch hours, **or** 20 million Shorts views. Channels already in the programme keep their status, so a big older channel can be monetized below the new numbers.
  - **Fan-funding tier (not ad revenue):** 500 subscribers and 3,000 watch hours or 3 million Shorts views unlocks fan funding, Creator Partnerships and Shopping. Mention it when a channel is past it but short of ads.
- Watch hours are an estimate (`summary.json` → g1: low, mid and high). Shorts views are a minimum (only fetched videos count). If inputs.md has Studio watch hours, use those.
- Verdict, in `g1_verdict`: **Likely qualifies** (meets a route even on the low estimate), **Getting close** (at least half way on the mid estimate), **Not yet**, **Can't tell** (subscriber count hidden).
- Status: Likely (qualifies), Not seen (doesn't), Can't tell. Never say a channel **is** monetized: YouTube doesn't publish that.

**G2 Sponsorships.** "sponsored by", "#ad", "paid promotion", "partnered with", sponsor discount codes, or a business-inquiries email in About.
- In use: a named sponsor in a description. Likely: an inquiries email or partnership wording only.

**G3 Affiliate links.** amzn.to, referral codes, "affiliate", tool discount links.

**G4 Own product or community.** Links to Skool, Gumroad, Stan, Kajabi, Teachable, Patreon, Substack paid tiers, a course or shop page. Use offer_page.json for member counts and price.

**G5 Services.** Calendly, "work with me", "book a call", a consulting or agency site.

**G6 Fan funding and merch.** Channel memberships ("Join"), Super Thanks, Patreon tips, Ko-fi, merch shop links. Usually Can't tell from public data.

**Suggestions.** At most 3 ways the channel could earn more (`monetization_suggestions`). Each must:
- come from this channel's own data (topic, audience, skills shown, links, inquiries email), quoted in `evidence`;
- give a `first_step` the owner could take this week;
- never be generic ("start a merch store" fits any channel; don't write it unless the data points to it).

---

## Report verdict (top of report)

**Channel type** (`channel_type`):
- **Client channel:** A1 Pass or Weak (a paid offer to viewers, or a hint of paid work for them).
- **Audience channel:** A1 Fail, but G1 or G2 is In use or Likely (earns from ads or sponsors).
- **Not set up yet:** A1 Fail, and no income signs.

**Proof of paying customers** (`proof`): list each piece with its source: inputs.md, offer page (member count, price), named clients or case studies, About or description claims with numbers ("1000+ members"), buyer comments. Empty list if none.

**Can this channel bring in clients?** (`verdict.can_bring_clients`):
- **Yes, already does:** A1 Pass, and at least one piece of proof.
- **Set up, not proven:** A1 Pass and A4 Pass, but no proof.
- **Not yet:** any other case where A1 is Pass or Weak.
- **No:** A1 Fail.
- Proof outweighs wording: a Weak A2 or A5 never lowers a proven channel. Show it as a fix ("where it leaks").
- For an Audience channel, the summary says it earns from its audience, not clients, and what would change if the owner wants clients.

**Top 3 fixes:** the three Fail/Weak fixes that would most improve client potential, ordered A before B–F.
