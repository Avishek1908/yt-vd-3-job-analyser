"""
Stage 1: Scrape job listings from Google Jobs (SerpAPI), We Work Remotely (RSS), and RemoteOK (JSON API).
Output: .tmp/raw_jobs.json
"""

import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone

import feedparser
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

# Resolve paths relative to project root
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(PROJECT_ROOT, ".tmp")
OUTPUT_FILE = os.path.join(TMP_DIR, "raw_jobs.json")

load_dotenv(os.path.join(PROJECT_ROOT, ".env"))


def scrape_google_jobs() -> list[dict]:
    """Scrape software engineering jobs via SerpAPI Google Jobs engine."""
    api_key = os.getenv("SERPAPI_API_KEY")
    if not api_key:
        print("[WARN] SERPAPI_API_KEY not set — skipping Google Jobs")
        return []

    jobs = []
    queries = ["software engineer", "software developer"]

    for query in queries:
        print(f"[Google Jobs] Searching: {query}")
        try:
            resp = requests.get(
                "https://serpapi.com/search",
                params={
                    "engine": "google_jobs",
                    "q": query,
                    "api_key": api_key,
                    "hl": "en",
                    "num": 40,
                },
                timeout=30,
            )
            resp.raise_for_status()
            data = resp.json()

            for job in data.get("jobs_results", []):
                description = job.get("description", "")
                # Truncate to 2000 chars — skills are mentioned early
                if len(description) > 2000:
                    description = description[:2000]

                jobs.append({
                    "title": job.get("title", ""),
                    "company": job.get("company_name", ""),
                    "description": description,
                    "source": "Google Jobs",
                    "location": job.get("location", ""),
                    "date_posted": job.get("detected_extensions", {}).get("posted_at", ""),
                })
        except requests.RequestException as e:
            print(f"[ERROR] Google Jobs ({query}): {e}")

        time.sleep(1)  # Rate limit between queries

    print(f"[Google Jobs] Found {len(jobs)} listings")
    return jobs


def scrape_weworkremotely() -> list[dict]:
    """Scrape programming jobs from We Work Remotely RSS feed."""
    print("[WWR] Fetching RSS feed...")
    jobs = []
    feed_url = "https://weworkremotely.com/categories/remote-programming-jobs.rss"

    try:
        feed = feedparser.parse(feed_url)

        for entry in feed.entries:
            # Strip HTML from description
            raw_html = entry.get("summary", "") or entry.get("description", "")
            soup = BeautifulSoup(raw_html, "html.parser")
            description = soup.get_text(separator=" ", strip=True)

            if len(description) > 2000:
                description = description[:2000]

            # Extract company from title (format: "Company: Job Title")
            title = entry.get("title", "")
            company = ""
            if ": " in title:
                company, title = title.split(": ", 1)

            jobs.append({
                "title": title,
                "company": company,
                "description": description,
                "source": "We Work Remotely",
                "location": "Remote",
                "date_posted": entry.get("published", ""),
            })
    except Exception as e:
        print(f"[ERROR] We Work Remotely: {e}")

    print(f"[WWR] Found {len(jobs)} listings")
    return jobs


def scrape_remoteok() -> list[dict]:
    """Scrape developer jobs from RemoteOK JSON API."""
    print("[RemoteOK] Fetching API...")
    jobs = []

    try:
        resp = requests.get(
            "https://remoteok.com/api",
            headers={"User-Agent": "MindGather/1.0 (job-market-research)"},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()

        # First item is metadata, skip it
        for item in data[1:]:
            tags = [t.lower() for t in item.get("tags", [])]
            position = item.get("position", "").lower()

            # Filter for dev/engineering roles
            dev_keywords = {"dev", "engineer", "developer", "programming", "software", "backend",
                           "frontend", "fullstack", "full-stack", "full stack", "devops", "sre",
                           "data", "ml", "ai", "python", "javascript", "golang", "rust", "java"}
            is_dev = any(kw in position for kw in dev_keywords) or any(kw in " ".join(tags) for kw in dev_keywords)

            if not is_dev:
                continue

            description = item.get("description", "")
            if len(description) > 2000:
                description = description[:2000]

            # Strip any remaining HTML
            soup = BeautifulSoup(description, "html.parser")
            description = soup.get_text(separator=" ", strip=True)

            jobs.append({
                "title": item.get("position", ""),
                "company": item.get("company", ""),
                "description": description,
                "source": "RemoteOK",
                "location": item.get("location", "Remote"),
                "date_posted": item.get("date", ""),
            })
    except requests.RequestException as e:
        print(f"[ERROR] RemoteOK: {e}")

    print(f"[RemoteOK] Found {len(jobs)} listings")
    return jobs


def deduplicate(jobs: list[dict]) -> list[dict]:
    """Remove duplicate jobs based on normalized title + company hash."""
    seen = set()
    unique = []

    for job in jobs:
        key = (job["title"].lower().strip() + "|" + job["company"].lower().strip())
        hash_key = hashlib.md5(key.encode()).hexdigest()

        if hash_key not in seen:
            seen.add(hash_key)
            unique.append(job)

    removed = len(jobs) - len(unique)
    if removed > 0:
        print(f"[Dedup] Removed {removed} duplicate listings")

    return unique


def main():
    os.makedirs(TMP_DIR, exist_ok=True)

    print(f"=== Scraping Jobs — {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} ===\n")

    # Scrape all sources
    all_jobs = []
    all_jobs.extend(scrape_google_jobs())
    all_jobs.extend(scrape_weworkremotely())
    all_jobs.extend(scrape_remoteok())

    if not all_jobs:
        print("\n[ERROR] No jobs scraped from any source!")
        sys.exit(1)

    # Deduplicate
    unique_jobs = deduplicate(all_jobs)

    # Save
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(unique_jobs, f, indent=2, ensure_ascii=False)

    print(f"\n=== Done: {len(unique_jobs)} unique jobs saved to .tmp/raw_jobs.json ===")
    return unique_jobs


if __name__ == "__main__":
    main()
