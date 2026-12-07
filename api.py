from fastapi import FastAPI, HTTPException, Query
from typing import Optional

import db
from matcher import ContributionAgent

app = FastAPI(
    title="OSS Contribution Finder API",
    description="Recommends GitHub issues to contribute to, ranked by skill fit, semantic similarity, complexity, and impact.",
    version="1.0.0",
)


@app.get("/")
def root():
    return {
        "message": "OSS Contribution Finder API",
        "issue_count": db.issue_count(),
        "docs": "/docs",
    }


@app.get("/recommendations")
def get_recommendations(
    skills: str = Query(..., description="Comma-separated skills, e.g. 'Python, FastAPI'"),
    interests: str = Query(..., description="Comma-separated interests, e.g. 'backend, databases'"),
    difficulty: str = Query("Intermediate", description="Beginner, Intermediate, or Hard"),
    top: int = Query(15, ge=1, le=50, description="Number of recommendations to return"),
):
    if db.issue_count() == 0:
        raise HTTPException(status_code=503, detail="Database is empty. Run crawler.py and embedder.py first.")

    difficulty = difficulty.strip().capitalize()
    if difficulty not in ("Beginner", "Intermediate", "Hard"):
        raise HTTPException(status_code=400, detail="difficulty must be Beginner, Intermediate, or Hard")

    skill_list = [s.strip() for s in skills.split(",") if s.strip()]
    interest_list = [i.strip() for i in interests.split(",") if i.strip()]

    if not skill_list or not interest_list:
        raise HTTPException(status_code=400, detail="skills and interests must each contain at least one value")

    agent = ContributionAgent(skill_list, interest_list, target_difficulty=difficulty)
    results = agent.recommend(top_n=top)

    return {
        "query": {"skills": skill_list, "interests": interest_list, "difficulty": difficulty},
        "count": len(results),
        "recommendations": results,
    }


@app.get("/stats")
def get_stats():
    """Basic visibility into what's in the database right now."""
    return {"total_issues": db.issue_count()}