"""
Discover trending repos via GitHub Search API, then crawl their issues.

Usage:
    python crawler.py

Requires GITHUB_TOKEN in .env.
"""

import os
import sys
import time
from datetime import datetime, timedelta

from github import Github, GithubException
from dotenv import load_dotenv

from config import (
    SEARCH_LANGUAGES, MIN_STARS, PUSHED_WITHIN_DAYS,
    REPOS_PER_LANGUAGE, MAX_TOTAL_REPOS,
    GOOD_ISSUE_LABELS, MAX_ISSUES_PER_REPO,
)
import db

load_dotenv()

def is_likely_non_code_repo(repo) -> bool:
    """
    Heuristic filter: skip repos that are curated lists/docs rather than
    actual software projects. Checks repo name and description for
    telltale keywords. Not perfect, but filters out the obvious cases
    (awesome-lists, book/tutorial collections) that otherwise dominate
    trending searches due to high star counts with low technical substance.
    """
    from config import EXCLUDE_REPO_KEYWORDS
    text = (repo.name + " " + (repo.description or "")).lower()
    return any(keyword in text for keyword in EXCLUDE_REPO_KEYWORDS)

def estimate_difficulty(title: str, body: str, labels: list, comment_count: int) -> str:
    body = body or ""
    label_names = [l.lower() for l in labels]
    has_beginner_label = any(
        "good first issue" in l or "good-first-issue" in l or "beginner" in l
        for l in label_names
    )
    score = len(body) / 100 * 0.15 + comment_count * 0.5
    if has_beginner_label:
        score -= 2
    if score <= 1:
        return "Beginner"
    elif score <= 4:
        return "Intermediate"
    else:
        return "Hard"


def has_linked_open_pr(repo, issue) -> bool:
    try:
        query = f"repo:{repo.full_name} is:pr is:open {issue.number} in:body"
        results = repo._requester.requestJsonAndCheck(
            "GET", "/search/issues", parameters={"q": query}
        )
        return results[1].get("total_count", 0) > 0
    except Exception:
        return False


def discover_trending_repos(gh: Github) -> list:
    """
    Query GitHub's Search API for repos that are currently popular AND
    recently active — this combination is the standard proxy for "trending"
    since GitHub doesn't expose its actual trending page via API.
    Returns a deduplicated list of repo full_names (e.g. "tiangolo/fastapi").
    """
    cutoff_date = (datetime.utcnow() - timedelta(days=PUSHED_WITHIN_DAYS)).strftime("%Y-%m-%d")
    discovered = []
    seen = set()

    for language in SEARCH_LANGUAGES:
        print(f"\nSearching trending {language} repos (stars>{MIN_STARS}, pushed after {cutoff_date})...")
        query = f"language:{language} stars:>{MIN_STARS} pushed:>{cutoff_date}"

        try:
            results = gh.search_repositories(query=query, sort="stars", order="desc")
        except GithubException as e:
            print(f"  Search failed for {language}: {e}")
            continue

        count_this_lang = 0
        for repo in results:
            if count_this_lang >= REPOS_PER_LANGUAGE:
                break
            if repo.full_name in seen:
                continue
            if is_likely_non_code_repo(repo):
                print(f"  Skipping (non-code): {repo.full_name}")
                continue

            seen.add(repo.full_name)
            discovered.append(repo)
            count_this_lang += 1

            # Log this repo as "discovered" this run — builds evidence over
            # time that repo selection is dynamic, not a fixed list.
            db.save_discovered_repo(
                repo_name=repo.full_name,
                stars=repo.stargazers_count,
                language=language,
                pushed_at=repo.pushed_at.isoformat() if repo.pushed_at else None,
            )
            print(f"  Found: {repo.full_name} ({repo.stargazers_count}⭐, pushed {repo.pushed_at})")

        time.sleep(2)  # be polite to search rate limits (stricter than core API)

        if len(discovered) >= MAX_TOTAL_REPOS:
            break

    return discovered[:MAX_TOTAL_REPOS]


def crawl_issues_for_repo(repo):
    """Crawl good-first-issue/help-wanted issues for one repo. Returns count saved."""
    stars = repo.stargazers_count
    saved = 0

    for label in GOOD_ISSUE_LABELS:
        if saved >= MAX_ISSUES_PER_REPO:
            break
        try:
            issues = repo.get_issues(state="open", labels=[label])
        except GithubException:
            continue

        for issue in issues:
            if saved >= MAX_ISSUES_PER_REPO:
                break
            if issue.pull_request is not None:
                continue

            labels = [l.name for l in issue.labels]
            comment_count = issue.comments
            difficulty = estimate_difficulty(issue.title, issue.body, labels, comment_count)
            open_pr = has_linked_open_pr(repo, issue)

            db.upsert_issue({
                "repo": repo.full_name,
                "language": repo.language,
                "issue_number": issue.number,
                "title": issue.title,
                "body": (issue.body or "")[:3000],
                "labels": labels,
                "stars": stars,
                "comment_count": comment_count,
                "difficulty": difficulty,
                "url": issue.html_url,
                "has_open_pr": open_pr,
            })
            saved += 1

        time.sleep(1)

    return saved


def crawl():
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        print("ERROR: Set GITHUB_TOKEN in your .env file.")
        sys.exit(1)

    gh = Github(token, per_page=50)
    db.init_db()

    print("=== Phase 1a: Discovering trending repos ===")
    trending_repos = discover_trending_repos(gh)
    print(f"\nDiscovered {len(trending_repos)} trending repos this run.")

    if not trending_repos:
        print("No repos discovered — check your search criteria in config.py (MIN_STARS, PUSHED_WITHIN_DAYS).")
        return

    print("\n=== Phase 1b: Crawling issues from discovered repos ===")
    total_saved = 0
    for repo in trending_repos:
        print(f"\n--- Crawling {repo.full_name} ---")
        try:
            saved = crawl_issues_for_repo(repo)
            print(f"  Saved {saved} issues")
            total_saved += saved
        except GithubException as e:
            print(f"  Error crawling {repo.full_name}: {e}")
            continue

    print(f"\nDone. Total issues in DB: {db.issue_count()} (added/updated {total_saved} this run)")


if __name__ == "__main__":
    crawl()