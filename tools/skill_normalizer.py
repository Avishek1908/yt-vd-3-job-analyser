"""
Skill name normalizer — merges aliases into canonical names.
Used by extract_skills.py as a post-processing step.
"""

# Canonical name → list of aliases (all lowercase)
SKILL_ALIASES = {
    # Languages
    "Python": ["python", "python3", "py"],
    "JavaScript": ["javascript", "js", "ecmascript"],
    "TypeScript": ["typescript", "ts"],
    "Java": ["java"],
    "C#": ["c#", "csharp", "c-sharp"],
    "C++": ["c++", "cpp"],
    "Go": ["go", "golang"],
    "Rust": ["rust"],
    "Ruby": ["ruby"],
    "PHP": ["php"],
    "Swift": ["swift"],
    "Kotlin": ["kotlin"],
    "Scala": ["scala"],
    "R": ["r language", "r programming"],
    "SQL": ["sql"],
    "Bash": ["bash", "shell", "shell scripting"],

    # Frontend Frameworks
    "React": ["react", "react.js", "reactjs", "react js"],
    "Angular": ["angular", "angularjs", "angular.js"],
    "Vue": ["vue", "vue.js", "vuejs", "vue js"],
    "Next.js": ["next.js", "nextjs", "next js", "next"],
    "Svelte": ["svelte", "sveltekit"],
    "HTML/CSS": ["html", "css", "html/css", "html5", "css3"],
    "Tailwind CSS": ["tailwind", "tailwind css", "tailwindcss"],

    # Backend Frameworks
    "Node.js": ["node.js", "nodejs", "node js", "node"],
    "Django": ["django"],
    "Flask": ["flask"],
    "FastAPI": ["fastapi", "fast api"],
    "Express": ["express", "express.js", "expressjs"],
    "Spring": ["spring", "spring boot", "springboot"],
    "Ruby on Rails": ["rails", "ruby on rails", "ror"],
    ".NET": [".net", "dotnet", "asp.net", "asp.net core"],

    # Databases
    "PostgreSQL": ["postgresql", "postgres", "psql"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "Elasticsearch": ["elasticsearch", "elastic search", "elastic"],
    "DynamoDB": ["dynamodb", "dynamo db"],
    "SQLite": ["sqlite"],
    "Cassandra": ["cassandra"],
    "Neo4j": ["neo4j"],

    # Cloud
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure", "microsoft azure"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Vercel": ["vercel"],
    "Heroku": ["heroku"],
    "Cloudflare": ["cloudflare"],

    # DevOps & Infrastructure
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Terraform": ["terraform"],
    "CI/CD": ["ci/cd", "cicd", "ci cd", "continuous integration", "continuous deployment"],
    "GitHub Actions": ["github actions"],
    "Jenkins": ["jenkins"],
    "Ansible": ["ansible"],
    "Linux": ["linux", "unix"],
    "Nginx": ["nginx"],

    # Data & ML
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
    "Spark": ["spark", "apache spark", "pyspark"],
    "Kafka": ["kafka", "apache kafka"],
    "Airflow": ["airflow", "apache airflow"],
    "dbt": ["dbt"],

    # AI/LLM
    "LLM": ["llm", "llms", "large language model", "large language models"],
    "LangChain": ["langchain"],
    "OpenAI API": ["openai", "openai api", "gpt api"],
    "RAG": ["rag", "retrieval augmented generation"],
    "Prompt Engineering": ["prompt engineering"],

    # Tools
    "Git": ["git"],
    "REST API": ["rest", "rest api", "restful", "restful api"],
    "GraphQL": ["graphql"],
    "gRPC": ["grpc"],
    "Webpack": ["webpack"],
    "Vite": ["vite"],

    # Methodologies
    "Agile": ["agile", "agile methodology"],
    "Scrum": ["scrum"],
    "TDD": ["tdd", "test driven development", "test-driven development"],
    "Microservices": ["microservices", "micro services"],

    # Soft Skills
    "Communication": ["communication", "communication skills"],
    "Leadership": ["leadership"],
    "Problem Solving": ["problem solving", "problem-solving"],
    "Teamwork": ["teamwork", "collaboration", "team player"],
}

# Build reverse lookup: alias → canonical name
_ALIAS_MAP = {}
for canonical, aliases in SKILL_ALIASES.items():
    for alias in aliases:
        _ALIAS_MAP[alias.lower()] = canonical


def normalize(skill_name: str) -> str:
    """Normalize a skill name to its canonical form."""
    key = skill_name.strip().lower()
    return _ALIAS_MAP.get(key, skill_name.strip())


def normalize_list(skills: list[str]) -> list[str]:
    """Normalize a list of skill names, removing duplicates."""
    seen = set()
    result = []
    for skill in skills:
        normalized = normalize(skill)
        if normalized not in seen:
            seen.add(normalized)
            result.append(normalized)
    return result
