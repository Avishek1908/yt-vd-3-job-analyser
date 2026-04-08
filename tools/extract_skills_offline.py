"""
Offline skill extractor — scans job descriptions for known skills
using keyword matching from the skill_normalizer dictionary.
No API calls needed. Used for testing/demo when OpenAI key is unavailable.

Input: .tmp/raw_jobs.json
Output: .tmp/extracted_skills.json
"""

import json
import os
import re
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS_DIR)

TMP_DIR = os.path.join(PROJECT_ROOT, ".tmp")
INPUT_FILE = os.path.join(TMP_DIR, "raw_jobs.json")
OUTPUT_FILE = os.path.join(TMP_DIR, "extracted_skills.json")

# Skill → category mapping for keyword search
SKILL_PATTERNS = {
    # Languages
    "Python": ("language", [r"\bpython\b"]),
    "JavaScript": ("language", [r"\bjavascript\b", r"\bjs\b"]),
    "TypeScript": ("language", [r"\btypescript\b", r"\bts\b"]),
    "Java": ("language", [r"\bjava\b(?!script)"]),
    "C#": ("language", [r"\bc#\b", r"\bcsharp\b"]),
    "C++": ("language", [r"\bc\+\+\b", r"\bcpp\b"]),
    "Go": ("language", [r"\bgolang\b", r"\bgo\b(?:\s+(?:lang|developer|engineer))"]),
    "Rust": ("language", [r"\brust\b"]),
    "Ruby": ("language", [r"\bruby\b"]),
    "PHP": ("language", [r"\bphp\b"]),
    "Swift": ("language", [r"\bswift\b"]),
    "Kotlin": ("language", [r"\bkotlin\b"]),
    "Scala": ("language", [r"\bscala\b"]),
    "SQL": ("language", [r"\bsql\b"]),
    "Bash": ("language", [r"\bbash\b", r"\bshell\s*script"]),
    "HTML/CSS": ("language", [r"\bhtml\b", r"\bcss\b"]),
    "R": ("language", [r"\br\s+programming\b", r"\br\s+language\b"]),

    # Frontend Frameworks
    "React": ("framework", [r"\breact\b", r"\breact\.js\b", r"\breactjs\b"]),
    "Angular": ("framework", [r"\bangular\b"]),
    "Vue": ("framework", [r"\bvue\b", r"\bvue\.js\b", r"\bvuejs\b"]),
    "Next.js": ("framework", [r"\bnext\.js\b", r"\bnextjs\b"]),
    "Svelte": ("framework", [r"\bsvelte\b"]),
    "Tailwind CSS": ("framework", [r"\btailwind\b"]),

    # Backend Frameworks
    "Node.js": ("framework", [r"\bnode\.js\b", r"\bnodejs\b", r"\bnode\b"]),
    "Django": ("framework", [r"\bdjango\b"]),
    "Flask": ("framework", [r"\bflask\b"]),
    "FastAPI": ("framework", [r"\bfastapi\b"]),
    "Express": ("framework", [r"\bexpress\.js\b", r"\bexpressjs\b", r"\bexpress\b"]),
    "Spring": ("framework", [r"\bspring\s*boot\b", r"\bspring\b"]),
    "Ruby on Rails": ("framework", [r"\brails\b", r"\bruby on rails\b"]),
    ".NET": ("framework", [r"\.net\b", r"\bdotnet\b", r"\basp\.net\b"]),
    "Laravel": ("framework", [r"\blaravel\b"]),

    # Databases
    "PostgreSQL": ("database", [r"\bpostgres\b", r"\bpostgresql\b"]),
    "MySQL": ("database", [r"\bmysql\b"]),
    "MongoDB": ("database", [r"\bmongodb\b", r"\bmongo\b"]),
    "Redis": ("database", [r"\bredis\b"]),
    "Elasticsearch": ("database", [r"\belasticsearch\b", r"\belastic\b"]),
    "DynamoDB": ("database", [r"\bdynamodb\b"]),
    "SQLite": ("database", [r"\bsqlite\b"]),
    "Cassandra": ("database", [r"\bcassandra\b"]),
    "Supabase": ("database", [r"\bsupabase\b"]),
    "Firebase": ("database", [r"\bfirebase\b"]),

    # Cloud
    "AWS": ("cloud", [r"\baws\b", r"\bamazon web services\b"]),
    "Azure": ("cloud", [r"\bazure\b"]),
    "GCP": ("cloud", [r"\bgcp\b", r"\bgoogle cloud\b"]),
    "Vercel": ("cloud", [r"\bvercel\b"]),
    "Heroku": ("cloud", [r"\bheroku\b"]),
    "Cloudflare": ("cloud", [r"\bcloudflare\b"]),
    "DigitalOcean": ("cloud", [r"\bdigitalocean\b"]),

    # DevOps
    "Docker": ("devops", [r"\bdocker\b"]),
    "Kubernetes": ("devops", [r"\bkubernetes\b", r"\bk8s\b"]),
    "Terraform": ("devops", [r"\bterraform\b"]),
    "CI/CD": ("devops", [r"\bci/cd\b", r"\bcicd\b", r"\bcontinuous integration\b", r"\bcontinuous deployment\b"]),
    "GitHub Actions": ("devops", [r"\bgithub actions\b"]),
    "Jenkins": ("devops", [r"\bjenkins\b"]),
    "Ansible": ("devops", [r"\bansible\b"]),
    "Linux": ("devops", [r"\blinux\b", r"\bunix\b"]),
    "Nginx": ("devops", [r"\bnginx\b"]),
    "Datadog": ("devops", [r"\bdatadog\b"]),
    "Prometheus": ("devops", [r"\bprometheus\b"]),
    "Grafana": ("devops", [r"\bgrafana\b"]),

    # AI/ML/Data
    "TensorFlow": ("framework", [r"\btensorflow\b"]),
    "PyTorch": ("framework", [r"\bpytorch\b"]),
    "Pandas": ("tool", [r"\bpandas\b"]),
    "NumPy": ("tool", [r"\bnumpy\b"]),
    "Scikit-learn": ("tool", [r"\bscikit-learn\b", r"\bsklearn\b"]),
    "Spark": ("tool", [r"\bspark\b", r"\bpyspark\b"]),
    "Kafka": ("tool", [r"\bkafka\b"]),
    "Airflow": ("tool", [r"\bairflow\b"]),
    "dbt": ("tool", [r"\bdbt\b"]),
    "LLM": ("tool", [r"\bllm\b", r"\blarge language model\b"]),
    "LangChain": ("framework", [r"\blangchain\b"]),
    "OpenAI API": ("tool", [r"\bopenai\b"]),
    "RAG": ("tool", [r"\brag\b", r"\bretrieval.augmented\b"]),
    "Machine Learning": ("tool", [r"\bmachine learning\b", r"\bml\b"]),
    "Deep Learning": ("tool", [r"\bdeep learning\b"]),
    "NLP": ("tool", [r"\bnlp\b", r"\bnatural language processing\b"]),
    "Computer Vision": ("tool", [r"\bcomputer vision\b"]),

    # Tools
    "Git": ("tool", [r"\bgit\b(?!hub)"]),
    "GitHub": ("tool", [r"\bgithub\b"]),
    "GitLab": ("tool", [r"\bgitlab\b"]),
    "REST API": ("tool", [r"\brest\s*api\b", r"\brestful\b"]),
    "GraphQL": ("tool", [r"\bgraphql\b"]),
    "gRPC": ("tool", [r"\bgrpc\b"]),
    "Webpack": ("tool", [r"\bwebpack\b"]),
    "Vite": ("tool", [r"\bvite\b"]),
    "Figma": ("tool", [r"\bfigma\b"]),
    "Jira": ("tool", [r"\bjira\b"]),
    "Slack": ("tool", [r"\bslack\b"]),
    "Prisma": ("tool", [r"\bprisma\b"]),
    "Stripe": ("tool", [r"\bstripe\b"]),
    "Twilio": ("tool", [r"\btwilio\b"]),
    "Sentry": ("tool", [r"\bsentry\b"]),
    "Webpack": ("tool", [r"\bwebpack\b"]),

    # Methodologies
    "Agile": ("methodology", [r"\bagile\b"]),
    "Scrum": ("methodology", [r"\bscrum\b"]),
    "TDD": ("methodology", [r"\btdd\b", r"\btest.driven\b"]),
    "Microservices": ("methodology", [r"\bmicroservices?\b"]),
    "DevOps": ("methodology", [r"\bdevops\b"]),

    # Soft Skills
    "Communication": ("soft_skill", [r"\bcommunication\b"]),
    "Leadership": ("soft_skill", [r"\bleadership\b"]),
    "Problem Solving": ("soft_skill", [r"\bproblem.solving\b"]),
    "Teamwork": ("soft_skill", [r"\bteamwork\b", r"\bcollaborat\b", r"\bteam player\b"]),
    "Mentoring": ("soft_skill", [r"\bmentor\b"]),
}


def extract_from_text(text: str) -> list[dict]:
    """Extract skills from text using regex pattern matching."""
    text_lower = text.lower()
    found = []
    seen = set()

    for skill_name, (category, patterns) in SKILL_PATTERNS.items():
        if skill_name in seen:
            continue
        for pattern in patterns:
            if re.search(pattern, text_lower):
                found.append({"name": skill_name, "category": category})
                seen.add(skill_name)
                break

    return found


def main():
    if not os.path.exists(INPUT_FILE):
        print(f"[ERROR] Input file not found: {INPUT_FILE}")
        print("Run scrape_jobs.py first.")
        sys.exit(1)

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        jobs = json.load(f)

    print(f"=== Extracting Skills (Offline Mode) from {len(jobs)} Jobs ===\n")

    output = []
    total_skills = 0

    for i, job in enumerate(jobs):
        # Combine title + description for better matching
        full_text = f"{job['title']} {job['description']}"
        skills = extract_from_text(full_text)
        total_skills += len(skills)

        output.append({
            "title": job["title"],
            "company": job["company"],
            "source": job["source"],
            "skills": skills,
        })

    jobs_with_skills = sum(1 for j in output if j["skills"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"Total skill mentions: {total_skills}")
    print(f"Jobs with skills found: {jobs_with_skills}/{len(jobs)}")
    print(f"\n=== Done: saved to .tmp/extracted_skills.json ===")

    return output


if __name__ == "__main__":
    main()
