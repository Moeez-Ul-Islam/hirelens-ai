"""Curated skill list and synonym / related-skill groups.

Canonical skill -> aliases (exact match variants) and related skills
(partial credit in scoring).
"""

# canonical: {"aliases": [...], "related": [...]}
SKILL_GROUPS = {
    "python": {"aliases": ["python3"], "related": ["django", "fastapi", "flask"]},
    "django": {"aliases": ["django rest framework", "drf"], "related": ["python", "fastapi", "flask", "postgresql"]},
    "fastapi": {"aliases": [], "related": ["python", "django", "flask"]},
    "flask": {"aliases": [], "related": ["python", "django", "fastapi"]},
    "javascript": {"aliases": ["js", "ecmascript"], "related": ["typescript", "react", "node.js"]},
    "typescript": {"aliases": ["ts"], "related": ["javascript", "react", "next.js"]},
    "react": {"aliases": ["react.js", "reactjs"], "related": ["next.js", "javascript", "typescript"]},
    "next.js": {"aliases": ["nextjs", "next js"], "related": ["react", "typescript", "javascript"]},
    "node.js": {"aliases": ["nodejs", "node"], "related": ["javascript", "express"]},
    "express": {"aliases": ["express.js"], "related": ["node.js", "javascript"]},
    "postgresql": {"aliases": ["postgres", "psql"], "related": ["mysql", "sql", "sqlite"]},
    "mysql": {"aliases": [], "related": ["postgresql", "sql"]},
    "sql": {"aliases": [], "related": ["postgresql", "mysql", "sqlite"]},
    "sqlite": {"aliases": [], "related": ["sql", "postgresql"]},
    "mongodb": {"aliases": ["mongo"], "related": ["nosql", "postgresql"]},
    "redis": {"aliases": [], "related": ["celery", "postgresql"]},
    "celery": {"aliases": [], "related": ["redis", "python", "django"]},
    "docker": {"aliases": ["docker compose", "containers"], "related": ["kubernetes", "ci/cd"]},
    "kubernetes": {"aliases": ["k8s"], "related": ["docker", "aws"]},
    "aws": {"aliases": ["amazon web services"], "related": ["azure", "gcp", "docker"]},
    "azure": {"aliases": ["microsoft azure"], "related": ["aws", "gcp"]},
    "gcp": {"aliases": ["google cloud", "google cloud platform"], "related": ["aws", "azure"]},
    "git": {"aliases": ["github", "gitlab"], "related": ["ci/cd"]},
    "ci/cd": {"aliases": ["ci cd", "github actions", "continuous integration"], "related": ["docker", "git"]},
    "machine learning": {"aliases": ["ml"], "related": ["deep learning", "scikit-learn", "pytorch", "tensorflow"]},
    "deep learning": {"aliases": ["dl", "neural networks"], "related": ["machine learning", "pytorch", "tensorflow"]},
    "pytorch": {"aliases": ["torch"], "related": ["tensorflow", "deep learning"]},
    "tensorflow": {"aliases": ["keras"], "related": ["pytorch", "deep learning"]},
    "scikit-learn": {"aliases": ["sklearn"], "related": ["machine learning", "pandas", "numpy"]},
    "pandas": {"aliases": [], "related": ["numpy", "python", "data analysis"]},
    "numpy": {"aliases": [], "related": ["pandas", "python"]},
    "data analysis": {"aliases": ["data analytics"], "related": ["pandas", "sql", "power bi", "excel"]},
    "power bi": {"aliases": ["powerbi"], "related": ["data analysis", "excel", "sql"]},
    "excel": {"aliases": ["microsoft excel"], "related": ["data analysis", "power bi"]},
    "langchain": {"aliases": ["langgraph"], "related": ["rag", "llm", "openai"]},
    "rag": {"aliases": ["retrieval augmented generation", "retrieval-augmented generation"], "related": ["langchain", "llm", "vector database"]},
    "llm": {"aliases": ["large language models", "large language model"], "related": ["rag", "langchain", "openai", "groq"]},
    "openai": {"aliases": ["openai api", "gpt"], "related": ["llm", "groq", "langchain"]},
    "groq": {"aliases": ["groq api"], "related": ["llm", "openai"]},
    "n8n": {"aliases": [], "related": ["zapier", "make.com", "automation"]},
    "zapier": {"aliases": [], "related": ["n8n", "make.com", "automation"]},
    "make.com": {"aliases": ["make", "integromat"], "related": ["n8n", "zapier", "automation"]},
    "automation": {"aliases": ["workflow automation", "business automation"], "related": ["n8n", "zapier"]},
    "rest api": {"aliases": ["restful", "rest apis", "api development"], "related": ["django", "fastapi", "node.js"]},
    "html": {"aliases": ["html5"], "related": ["css", "javascript"]},
    "css": {"aliases": ["css3", "tailwind", "tailwind css"], "related": ["html", "javascript"]},
    "java": {"aliases": [], "related": ["spring", "kotlin"]},
    "spring": {"aliases": ["spring boot"], "related": ["java"]},
    "c#": {"aliases": ["csharp", "c sharp"], "related": [".net", "asp.net"]},
    ".net": {"aliases": ["dotnet", ".net core", "asp.net core"], "related": ["c#", "asp.net"]},
    "asp.net": {"aliases": [], "related": ["c#", ".net"]},
    "c++": {"aliases": ["cpp"], "related": ["c"]},
    "php": {"aliases": ["laravel"], "related": ["mysql", "javascript"]},
    "go": {"aliases": ["golang"], "related": ["docker", "kubernetes"]},
    "rust": {"aliases": [], "related": ["go", "c++"]},
    "testing": {"aliases": ["unit testing", "pytest", "jest", "test automation"], "related": ["ci/cd", "git"]},
    "communication": {"aliases": ["communication skills"], "related": ["teamwork"]},
    "teamwork": {"aliases": ["team work", "collaboration"], "related": ["communication"]},
    "project management": {"aliases": ["agile", "scrum", "jira"], "related": ["communication", "teamwork"]},
    "computer vision": {"aliases": ["opencv", "yolo", "image processing"], "related": ["deep learning", "pytorch"]},
    "nlp": {"aliases": ["natural language processing"], "related": ["llm", "machine learning"]},
    "vector database": {"aliases": ["pinecone", "chroma", "pgvector", "faiss"], "related": ["rag", "llm"]},
}

CURATED_SKILLS = sorted(SKILL_GROUPS.keys())


def normalize_skill(skill):
    """Map a free-text skill to its canonical form if known."""
    s = (skill or "").strip().lower()
    if s in SKILL_GROUPS:
        return s
    for canonical, group in SKILL_GROUPS.items():
        if s in group["aliases"]:
            return canonical
    return s


def related_skills(skill):
    canonical = normalize_skill(skill)
    group = SKILL_GROUPS.get(canonical)
    return list(group["related"]) if group else []
