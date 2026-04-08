# Daily Job Market Report

Standard operating procedure for the Mind-Gather daily pipeline.

## Objective

Scrape software engineering job listings, extract in-demand skills using AI, analyze trends, and deliver a clean PDF report via email — every day.

## Pipeline Stages

### Stage 1: Scrape Jobs (`tools/scrape_jobs.py`)

**What it does:** Pulls job listings from three sources and saves them to `.tmp/raw_jobs.json`.

| Source | Method | Rate Limits |
|--------|--------|-------------|
| Google Jobs | SerpAPI API | 100 searches/month (free tier), 1s delay between calls |
| We Work Remotely | RSS feed | None — public feed |
| RemoteOK | JSON API | Requires User-Agent header, 1s courtesy delay |

**Output:** `.tmp/raw_jobs.json` — deduplicated list of `{title, company, description, source, location, date_posted}`

**Edge cases:**
- If SerpAPI key is missing, it skips Google Jobs and uses the other two sources
- If RemoteOK blocks requests, it retries with backoff
- Descriptions are truncated to 2000 chars to save on OpenAI costs

### Stage 2: Extract Skills (`tools/extract_skills.py`)

**What it does:** Sends job descriptions to OpenAI gpt-4o-mini in batches of 10, asking it to extract skills and categorize them.

**Categories:** language, framework, database, cloud, devops, tool, methodology, soft_skill

**Output:** `.tmp/extracted_skills.json` — each job annotated with its skills

**Edge cases:**
- If a batch fails, empty results are recorded for those jobs
- Skill names are normalized post-extraction (e.g., "React.js" → "React")
- Cost: ~$0.01/day for 150 job descriptions

### Stage 3: Analyze Skills (`tools/analyze_skills.py`)

**What it does:** Pure Python analysis — no API calls. Counts skill frequencies, ranks by demand, groups by category, generates learning roadmap.

**Output:** `.tmp/analysis.json` with:
- `ranked_skills` — all skills ranked by frequency
- `by_category` — skills grouped into categories
- `learning_roadmap` — 3-phase learning path based on demand

**Trend tracking:** If `.tmp/analysis_prev.json` exists (from yesterday), it computes rising/falling trends per skill.

### Stage 4: Generate Report (`tools/generate_report.py`)

**What it does:** Builds a professional PDF report and emails it via Resend.

**PDF contents:**
1. Summary stats (jobs analyzed, skills found, sources)
2. Top 20 skills table with rank, category, count, %, trend
3. Skills by category breakdown
4. 3-phase learning roadmap

**Output:** `.tmp/report_{date}.pdf` + email to configured address

## Running the Pipeline

**Full pipeline:** `python tools/run_daily.py`

**Individual stages:** Run any stage independently (useful for testing or re-running after a fix):
```bash
python tools/scrape_jobs.py
python tools/extract_skills.py
python tools/analyze_skills.py
python tools/generate_report.py
```

## Intermediate Files

All intermediate data lives in `.tmp/` and is disposable:

| File | Created by | Used by |
|------|-----------|---------|
| `raw_jobs.json` | scrape_jobs | extract_skills |
| `extracted_skills.json` | extract_skills | analyze_skills |
| `analysis.json` | analyze_skills | generate_report |
| `analysis_prev.json` | run_daily (copy) | analyze_skills (trends) |
| `report_{date}.pdf` | generate_report | emailed, then disposable |
| `run_log_{date}.txt` | run_daily | debugging |

## Cost Breakdown

| Service | Daily Cost | Monthly Cost |
|---------|-----------|-------------|
| SerpAPI | ~2-3 searches | Free tier (100/month) |
| OpenAI gpt-4o-mini | ~$0.01 | ~$0.30 |
| Resend | 1 email | Free tier (100/day) |
| **Total** | **~$0.01** | **~$0.30** |

## Lessons Learned

_(Update this section as issues arise)_

- RemoteOK requires a User-Agent header or returns 403
- SerpAPI free tier resets on the 1st of each month
- Job descriptions beyond 2000 chars rarely contain additional skill mentions
