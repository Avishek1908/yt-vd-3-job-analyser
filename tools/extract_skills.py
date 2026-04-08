"""
Stage 2: Extract skills from job descriptions using Claude claude-haiku-4-5-20251001.
Input: .tmp/raw_jobs.json
Output: .tmp/extracted_skills.json
"""

import json
import os
import sys

import anthropic
from dotenv import load_dotenv

from skill_normalizer import normalize

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(PROJECT_ROOT, ".tmp")
INPUT_FILE = os.path.join(TMP_DIR, "raw_jobs.json")
OUTPUT_FILE = os.path.join(TMP_DIR, "extracted_skills.json")

load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

EXTRACTION_PROMPT = """You are a job market analyst. Extract all technical skills, tools, frameworks, languages, and methodologies mentioned in these job descriptions.

For each job, return the skills found with their category.

Categories (use exactly these):
- language (programming languages)
- framework (libraries, frameworks, SDKs)
- database (databases, data stores, caches)
- cloud (cloud platforms, services)
- devops (CI/CD, containers, infrastructure)
- tool (development tools, editors, platforms)
- methodology (agile, scrum, TDD, etc.)
- soft_skill (communication, leadership, etc.)

Return ONLY valid JSON in this exact format:
{
  "jobs": [
    {
      "index": 0,
      "skills": [
        {"name": "Python", "category": "language"},
        {"name": "React", "category": "framework"}
      ]
    }
  ]
}

Rules:
- Use the most common/canonical name for each skill (e.g., "React" not "React.js")
- Include ALL skills mentioned, even if listed in requirements or nice-to-haves
- Do not invent skills not mentioned in the text
- If a job description is too vague, return an empty skills array for that job"""


def extract_batch(client: anthropic.Anthropic, jobs: list[dict], start_index: int) -> list[dict]:
    """Extract skills from a batch of job descriptions."""
    descriptions = []
    for i, job in enumerate(jobs):
        descriptions.append(f"--- Job {start_index + i} ---\nTitle: {job['title']}\nCompany: {job['company']}\nDescription: {job['description']}")

    user_message = "\n\n".join(descriptions)

    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=4000,
        temperature=0.1,
        system=EXTRACTION_PROMPT,
        messages=[
            {"role": "user", "content": user_message},
        ],
    )

    content = response.content[0].text.strip()
    # Strip markdown code fences if present
    if content.startswith("```"):
        content = content.split("```", 2)[1]
        if content.startswith("json"):
            content = content[4:]
        content = content.rsplit("```", 1)[0].strip()
    parsed = json.loads(content)
    return parsed.get("jobs", [])


def main():
    if not os.path.exists(INPUT_FILE):
        print(f"[ERROR] Input file not found: {INPUT_FILE}")
        print("Run scrape_jobs.py first.")
        sys.exit(1)

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("[ERROR] ANTHROPIC_API_KEY not set in .env")
        sys.exit(1)

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        jobs = json.load(f)

    print(f"=== Extracting Skills from {len(jobs)} Jobs ===\n")

    client = anthropic.Anthropic(api_key=api_key)
    batch_size = 10
    all_results = []

    for i in range(0, len(jobs), batch_size):
        batch = jobs[i : i + batch_size]
        batch_num = (i // batch_size) + 1
        total_batches = (len(jobs) + batch_size - 1) // batch_size
        print(f"[Batch {batch_num}/{total_batches}] Processing jobs {i+1}-{i+len(batch)}...")

        try:
            batch_results = extract_batch(client, batch, i)

            # Normalize skill names
            for job_result in batch_results:
                for skill in job_result.get("skills", []):
                    skill["name"] = normalize(skill["name"])

            all_results.extend(batch_results)
        except Exception as e:
            print(f"[ERROR] Batch {batch_num} failed: {e}")
            # Add empty results for failed batch
            for j in range(len(batch)):
                all_results.append({"index": i + j, "skills": []})

    # Combine job info with extracted skills
    output = []
    for i, job in enumerate(jobs):
        # Find matching result
        job_skills = []
        for result in all_results:
            if result.get("index") == i:
                job_skills = result.get("skills", [])
                break

        output.append({
            "title": job["title"],
            "company": job["company"],
            "source": job["source"],
            "skills": job_skills,
        })

    # Save
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    total_skills = sum(len(j["skills"]) for j in output)
    jobs_with_skills = sum(1 for j in output if j["skills"])
    print(f"\n=== Done: {total_skills} skill mentions from {jobs_with_skills}/{len(jobs)} jobs ===")
    print(f"Saved to .tmp/extracted_skills.json")

    return output


if __name__ == "__main__":
    main()
