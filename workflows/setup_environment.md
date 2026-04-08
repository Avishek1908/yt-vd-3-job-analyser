# Setup Environment

One-time setup for the Mind-Gather system.

## Prerequisites

- Python 3.11+ installed
- An email address to receive reports

## Steps

### 1. Create Virtual Environment

```bash
cd "c:\Users\Avishek Mukherjee\Desktop\Youtube channel\AI\mind-gather"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Get API Keys

**SerpAPI (Google Jobs scraping)**
1. Go to https://serpapi.com
2. Click "Register" — free tier gives 100 searches/month
3. After signup, go to https://serpapi.com/manage-api-key
4. Copy your API key

**OpenAI (Skills extraction)**
1. Go to https://platform.openai.com/api-keys
2. Create a new API key
3. Copy the key (uses gpt-4o-mini — costs ~$0.01/day)

**Resend (Email delivery)**
1. Go to https://resend.com
2. Sign up for a free account (100 emails/day)
3. Go to https://resend.com/api-keys
4. Create a new API key
5. Note: Free tier sends from `onboarding@resend.dev` — to use your own domain, verify it in Resend dashboard

### 3. Configure Environment

```bash
copy .env.example .env
```

Edit `.env` and fill in:
```
OPENAI_API_KEY=sk-...
SERPAPI_API_KEY=...
RESEND_API_KEY=re_...
REPORT_EMAIL_TO=your@email.com
REPORT_EMAIL_FROM=onboarding@resend.dev
```

### 4. Test Run

Test each stage independently:

```bash
# Activate venv first
.venv\Scripts\activate

# Stage 1: Scrape jobs
python tools/scrape_jobs.py

# Stage 2: Extract skills (uses OpenAI — costs a few cents)
python tools/extract_skills.py

# Stage 3: Analyze (no API calls)
python tools/analyze_skills.py

# Stage 4: Generate PDF + send email
python tools/generate_report.py
```

Or run the full pipeline:
```bash
python tools/run_daily.py
```

### 5. Schedule Daily Runs (Optional)

Open Command Prompt as Administrator and run:

```cmd
schtasks /create /tn "MindGather" /tr "\"c:\Users\Avishek Mukherjee\Desktop\Youtube channel\AI\mind-gather\.venv\Scripts\python.exe\" \"c:\Users\Avishek Mukherjee\Desktop\Youtube channel\AI\mind-gather\tools\run_daily.py\"" /sc daily /st 07:00
```

This runs the pipeline every day at 7:00 AM.

To remove the schedule:
```cmd
schtasks /delete /tn "MindGather" /f
```

To run it manually via Task Scheduler:
```cmd
schtasks /run /tn "MindGather"
```

## Troubleshooting

- **"SERPAPI_API_KEY not set"** — Check your `.env` file has the key without quotes
- **"OPENAI_API_KEY not set"** — Same as above
- **Email not received** — Check spam folder; Resend free tier uses `onboarding@resend.dev` as sender
- **No jobs found** — SerpAPI free tier may be exhausted (100/month); RemoteOK and WWR should still work
- **Import errors** — Make sure you activated the venv first
