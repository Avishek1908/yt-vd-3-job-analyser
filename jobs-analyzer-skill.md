# Jobs Analyzer Skill

**Project:** Mind-Gather  
**Path:** `c:\Users\Avishek Mukherjee\Desktop\Youtube channel\AI\mind-gather\`  
**Run command:** `python tools/run_daily.py`

---

## What This Skill Does

Scrapes job listings from Google Jobs, We Work Remotely, and RemoteOK, extracts in-demand skills using Claude, analyzes trends, and generates a career-guide PDF emailed daily.

---

## Pipeline (4 stages)

| Stage | Script | Input | Output |
|-------|--------|-------|--------|
| 1. Scrape | `tools/scrape_jobs.py` | — | `.tmp/raw_jobs.json` |
| 2. Extract skills | `tools/extract_skills.py` | `raw_jobs.json` | `.tmp/extracted_skills.json` |
| 3. Analyze | `tools/analyze_skills.py` | `extracted_skills.json` | `.tmp/analysis.json` |
| 4. Generate PDF | `tools/generate_report.py` | `analysis.json` | `.tmp/report_{date}.pdf` + email |

Run stages individually for debugging: `python tools/<script>.py`

---

## Required .env Keys

```
ANTHROPIC_API_KEY     # Claude (skill extraction + AI insights)
SERPAPI_API_KEY       # Google Jobs scraping
RESEND_API_KEY        # Email delivery
REPORT_EMAIL_TO       # Recipient address
REPORT_EMAIL_FROM     # Sender address
```

---

## PDF Structure (Career Guide Format)

### Per-skill card (top 8 skills)
- **Why it matters** — interpret the data, not restate it
- **What companies test** — actual interview format (live coding, system design, etc.)
- **Build this** — one portfolio project: "Build X that demonstrates Y"
- **Common mistake** — one sentence, the thing that eliminates most candidates
- **Roles unlocked** — specific job titles
- **Level** — entry / mid / high-paying
- **Urgency** — High / Medium / Optional
- **Do this** — one action starting with a verb

### PDF sections in order
1. Stats summary (jobs analyzed, skills found, sources)
2. Executive summary — 3–4 sentences, biggest takeaway first
3. What this means for you — 3 bullets: reassurance → focus → surprise
4. Top skills career guide (skill cards above)
5. Skill progression paths — combo chains: `[Skill] = basic` → `[Skill + X] = competitive` → `[Skill + X + Y] = job-ready + salary range`
6. If you do this → then this — 3 conditional action statements
7. Patterns & combinations — what the market hires as a bundle, not solo skills
8. Learning strategy — "starting from scratch" and "already know basics"; all steps as "build X that demonstrates Y"
9. What to ignore for now — skip list with market reasoning per skill
10. Real talk — honest takes, oversaturation, what most career advice gets wrong
11. 30-day action plan — Days 1–3, 4–7, 8–14, 15–30; every task is outcome-based
12. Role-based paths — role title, level badge, skill pills, market assessment
13. Skills data reference (raw table)
14. Full category breakdown

### Style rules
- Write like a career advisor, not an analyst
- Every section answers: "What should I do next?"
- No "learn X" — always "build X that demonstrates Y"
- No stats without interpretation
- Short sentences, no jargon, no long paragraphs

---

## AI Models Used

| Task | Model |
|------|-------|
| Skill extraction | `claude-haiku-4-5-20251001` (fast, cheap) |
| Career insights + PDF narrative | `claude-sonnet-4-20250514` |

---

## Cost (approximate)

| Service | Daily | Monthly |
|---------|-------|---------|
| SerpAPI | ~2–3 searches | Free tier (100/month) |
| Anthropic (Haiku) | ~$0.005 | ~$0.15 |
| Anthropic (Sonnet) | ~$0.02 | ~$0.60 |
| Resend | 1 email | Free tier (100/day) |

---

## Known Gotchas

- Claude returns JSON wrapped in markdown fences — strip before `json.loads()`
- Windows CP1252 encoding crashes on box-drawing characters — encode to CP1252 before writing to stdout
- RemoteOK requires a `User-Agent` header or returns 403
- SerpAPI free tier resets on the 1st of each month
- Truncate job descriptions to 2000 chars before sending to Claude — beyond that, no new skills appear
