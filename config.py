import os
from dotenv import load_dotenv

load_dotenv()

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
POSTGRES_DB = os.getenv("POSTGRES_DB", "oss_finder")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "")

SEARCH_LANGUAGES = ["Python", "JavaScript"]
MIN_STARS = 1000
PUSHED_WITHIN_DAYS = 30
REPOS_PER_LANGUAGE = 20
MAX_TOTAL_REPOS = 55

GOOD_ISSUE_LABELS = [
    "good first issue",
    "good-first-issue",
    "help wanted",
    "help-wanted",
]

# Repos whose name/description match these are curated lists, not codebases —
EXCLUDE_REPO_KEYWORDS = [
    "awesome", "free-programming-books", "list-of", "project-based-learning",
    "system-design-primer", "interview", "roadmap", "cheatsheet", "tutorial",
    "learning-path", "resources", "guide", "-book", "books",
]

MAX_ISSUES_PER_REPO = 30

MAX_PER_REPO_IN_RESULTS = 3  # cap how many issues from the same repo can appear in one result set

SCORE_WEIGHTS = {
    "semantic_similarity": 0.40,
    "skill_match": 0.30,
    "complexity_fit": 0.20,
    "impact": 0.10,
}

EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"