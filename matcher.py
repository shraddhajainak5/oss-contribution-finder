"""
The agent. Scores every issue against the user's skills/interests
on four dimensions, ranks them, and generates a reasoning string per
recommendation grounded in the actual score components.
"""

import numpy as np

from config import SCORE_WEIGHTS
import db
from embedder import build_user_profile_embedding

DIFFICULTY_RANK = {"Beginner": 0, "Intermediate": 1, "Hard": 2}


def cosine_similarity(a: list, b: list) -> float:
    a, b = np.array(a), np.array(b)
    denom = (np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)


def skill_match_score(user_skills: list, issue_labels: list, issue_title: str, issue_body: str, repo_name: str = "", repo_language: str = "") -> float:
    if not user_skills:
        return 0.0
    haystack = (
        " ".join(issue_labels).lower() + " "
        + issue_title.lower() + " "
        + (issue_body or "").lower() + " "
        + repo_name.lower() + " "
        + (repo_language or "").lower()
    )
    hits = sum(1 for skill in user_skills if skill.lower() in haystack)
    return hits / len(user_skills)


def complexity_fit_score(issue_difficulty: str, target_difficulty: str) -> float:
    issue_rank = DIFFICULTY_RANK.get(issue_difficulty, 1)
    target_rank = DIFFICULTY_RANK.get(target_difficulty, 1)
    gap = abs(issue_rank - target_rank)
    return max(0.0, 1.0 - gap * 0.5)


def normalize_impact(stars: int, max_stars: int) -> float:
    if max_stars == 0:
        return 0.0
    return min(1.0, stars / max_stars)


class ContributionAgent:
    def __init__(self, user_skills: list, user_interests: list, target_difficulty: str = "Intermediate"):
        self.user_skills = user_skills
        self.user_interests = user_interests
        self.target_difficulty = target_difficulty
        self.user_embedding = build_user_profile_embedding(user_skills, user_interests)

    def recommend(self, top_n: int = 15) -> list:
        issues = db.get_all_issues_with_embeddings()
        if not issues:
            return []

        max_stars = max((i["stars"] or 0) for i in issues)
        scored = []

        for issue in issues:
            similarity = cosine_similarity(self.user_embedding, issue["vector"])
            skill_score = skill_match_score(self.user_skills, issue["labels"], issue["title"], issue["body"], issue["repo"], issue.get("language", ""))
            complexity_score = complexity_fit_score(issue["difficulty"], self.target_difficulty)
            impact_score = normalize_impact(issue["stars"] or 0, max_stars)

            final_score = (
                similarity * SCORE_WEIGHTS["semantic_similarity"]
                + skill_score * SCORE_WEIGHTS["skill_match"]
                + complexity_score * SCORE_WEIGHTS["complexity_fit"]
                + impact_score * SCORE_WEIGHTS["impact"]
            )

            matched_skills = [s for s in self.user_skills if s.lower() in
                   (" ".join(issue["labels"]) + issue["title"] + issue["repo"] + (issue.get("language") or "")).lower()]

            reasoning = self._build_reasoning(similarity, matched_skills, issue)

            scored.append({
                "repo": issue["repo"],
                "issue_number": issue["issue_number"],
                "title": issue["title"],
                "url": issue["url"],
                "difficulty": issue["difficulty"],
                "stars": issue["stars"],
                "score": final_score,
                "reasoning": reasoning,
            })

        scored.sort(key=lambda x: x["score"], reverse=True)
        return self._apply_diversity_cap(scored, top_n)

    def _apply_diversity_cap(self, scored: list, top_n: int) -> list:
        """
        Walk the score-sorted list and take issues in order, but skip any
        issue from a repo that's already hit MAX_PER_REPO_IN_RESULTS — this
        keeps one or two high-scoring repos from crowding out the whole
        result set, so the final list spans more realistic contribution options.
        """
        from config import MAX_PER_REPO_IN_RESULTS
        repo_counts = {}
        diversified = []

        for item in scored:
            repo = item["repo"]
            count = repo_counts.get(repo, 0)
            if count >= MAX_PER_REPO_IN_RESULTS:
                continue
            diversified.append(item)
            repo_counts[repo] = count + 1
            if len(diversified) >= top_n:
                break

        return diversified

    def _build_reasoning(self, similarity, matched_skills, issue) -> str:
        parts = []
        if matched_skills:
            parts.append(f"matches your skills in {', '.join(matched_skills)}")
        if similarity > 0.5:
            parts.append(f"strong semantic fit with your interests ({similarity:.0%})")
        elif similarity > 0.3:
            parts.append(f"moderate topical overlap with your interests ({similarity:.0%})")
        if issue["difficulty"] == self.target_difficulty:
            parts.append(f"matches your target difficulty ({self.target_difficulty})")
        if not parts:
            parts.append("ranked lower — limited overlap with your stated skills/interests")
        return "; ".join(parts)