"""
Stage 3: Analyze extracted skills — rank, group, and generate learning roadmap.
Input: .tmp/extracted_skills.json
Output: .tmp/analysis.json
Pure Python, no API calls.
"""

import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP_DIR = os.path.join(PROJECT_ROOT, ".tmp")
INPUT_FILE = os.path.join(TMP_DIR, "extracted_skills.json")
OUTPUT_FILE = os.path.join(TMP_DIR, "analysis.json")
PREV_FILE = os.path.join(TMP_DIR, "analysis_prev.json")

# Category display order and roadmap phase mapping
CATEGORY_ORDER = ["language", "framework", "database", "cloud", "devops", "tool", "methodology", "soft_skill"]
CATEGORY_LABELS = {
    "language": "Programming Languages",
    "framework": "Frameworks & Libraries",
    "database": "Databases",
    "cloud": "Cloud Platforms",
    "devops": "DevOps & Infrastructure",
    "tool": "Tools & Platforms",
    "methodology": "Methodologies",
    "soft_skill": "Soft Skills",
}
ROADMAP_PHASES = {
    "Phase 1: Foundations": ["language", "database"],
    "Phase 2: Frameworks & Tools": ["framework", "tool"],
    "Phase 3: Cloud & DevOps": ["cloud", "devops"],
}


def load_previous_analysis() -> dict | None:
    """Load previous day's analysis for trend comparison."""
    if os.path.exists(PREV_FILE):
        with open(PREV_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def compute_trends(current_ranked: list[dict], previous: dict | None) -> list[dict]:
    """Compare current rankings against previous day."""
    if not previous:
        return current_ranked

    prev_counts = {}
    for skill in previous.get("ranked_skills", []):
        prev_counts[skill["name"]] = skill["count"]

    for skill in current_ranked:
        prev_count = prev_counts.get(skill["name"], 0)
        diff = skill["count"] - prev_count
        if diff > 0:
            skill["trend"] = f"+{diff}"
        elif diff < 0:
            skill["trend"] = str(diff)
        else:
            skill["trend"] = "="

    return current_ranked


def main():
    if not os.path.exists(INPUT_FILE):
        print(f"[ERROR] Input file not found: {INPUT_FILE}")
        print("Run extract_skills.py first.")
        sys.exit(1)

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        jobs = json.load(f)

    total_jobs = len(jobs)
    jobs_with_skills = sum(1 for j in jobs if j.get("skills"))
    print(f"=== Analyzing Skills from {jobs_with_skills}/{total_jobs} Jobs ===\n")

    # Count skill frequencies and track categories
    skill_counter = Counter()
    skill_categories = {}

    for job in jobs:
        seen_in_job = set()
        for skill in job.get("skills", []):
            name = skill["name"]
            category = skill.get("category", "tool")

            # Count each skill once per job (frequency = how many jobs mention it)
            if name not in seen_in_job:
                skill_counter[name] += 1
                seen_in_job.add(name)

            # Track category (use most common if conflict)
            if name not in skill_categories:
                skill_categories[name] = category

    # Build ranked skills list
    ranked_skills = []
    for rank, (name, count) in enumerate(skill_counter.most_common(), start=1):
        pct = round((count / jobs_with_skills) * 100, 1) if jobs_with_skills > 0 else 0
        ranked_skills.append({
            "rank": rank,
            "name": name,
            "category": skill_categories.get(name, "tool"),
            "category_label": CATEGORY_LABELS.get(skill_categories.get(name, "tool"), "Other"),
            "count": count,
            "pct_of_jobs": pct,
            "trend": "new",
        })

    # Compute trends against previous day
    previous = load_previous_analysis()
    ranked_skills = compute_trends(ranked_skills, previous)

    # Group by category
    by_category = {}
    for cat in CATEGORY_ORDER:
        cat_skills = [s for s in ranked_skills if s["category"] == cat]
        if cat_skills:
            by_category[cat] = {
                "label": CATEGORY_LABELS[cat],
                "skills": cat_skills,
            }

    # Generate learning roadmap
    learning_roadmap = {}
    for phase_name, categories in ROADMAP_PHASES.items():
        phase_skills = []
        for cat in categories:
            cat_data = by_category.get(cat, {})
            for skill in cat_data.get("skills", [])[:5]:  # Top 5 per category
                phase_skills.append({
                    "name": skill["name"],
                    "category": CATEGORY_LABELS.get(cat, cat),
                    "demand": f"{skill['pct_of_jobs']}% of jobs",
                })
        if phase_skills:
            learning_roadmap[phase_name] = phase_skills

    # Source breakdown
    source_counts = Counter(j.get("source", "Unknown") for j in jobs)

    # Build output
    analysis = {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "total_jobs_analyzed": total_jobs,
        "jobs_with_skills": jobs_with_skills,
        "sources": dict(source_counts),
        "total_unique_skills": len(ranked_skills),
        "ranked_skills": ranked_skills,
        "by_category": by_category,
        "learning_roadmap": learning_roadmap,
    }

    # Save
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(analysis, f, indent=2, ensure_ascii=False)

    # Print summary
    print(f"Total unique skills found: {len(ranked_skills)}")
    print(f"\nTop 10 In-Demand Skills:")
    for skill in ranked_skills[:10]:
        trend = f" ({skill['trend']})" if skill["trend"] != "new" else ""
        print(f"  {skill['rank']:>2}. {skill['name']:<20} {skill['count']:>3} jobs ({skill['pct_of_jobs']}%){trend}")

    print(f"\n=== Analysis saved to .tmp/analysis.json ===")
    return analysis


if __name__ == "__main__":
    main()
