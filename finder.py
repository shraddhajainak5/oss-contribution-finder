"""
CLI entry point.

Usage:
    python finder.py --skills "Python, FastAPI, PostgreSQL" --interests "backend, databases" --difficulty Intermediate --top 15 --save
"""

import argparse
from datetime import datetime

import db
from matcher import ContributionAgent


def parse_args():
    parser = argparse.ArgumentParser(description="OSS Contribution Finder Agent")
    parser.add_argument("--skills", required=True, help="Comma-separated skills")
    parser.add_argument("--interests", required=True, help="Comma-separated interests")
    parser.add_argument("--difficulty", default="Intermediate", choices=["Beginner", "Intermediate", "Hard"])
    parser.add_argument("--top", type=int, default=15)
    parser.add_argument("--save", action="store_true")
    return parser.parse_args()


def print_results(results, skills, interests):
    if not results:
        print("\nNo issues found. Run crawler.py and embedder.py first.")
        return

    print(f"\n{'='*70}")
    print(f"  {len(results)} Recommended Issues to Contribute To")
    print(f"  Skills: {skills} | Interests: {interests}")
    print(f"{'='*70}\n")

    for i, rec in enumerate(results, 1):
        print(f"{i}. {rec['repo']} #{rec['issue_number']} — {rec['title']}")
        print(f"   Match Score: {rec['score']:.0%}  |  Complexity: {rec['difficulty']}  |  {rec['stars']}⭐ stars")
        print(f"   Why: {rec['reasoning']}")
        print(f"   Link: {rec['url']}\n")


def save_results_md(results, skills, interests):
    ts = datetime.now().strftime("%Y-%m-%d_%H%M")
    path = f"data/recommendations_{ts}.md"
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# OSS Contribution Recommendations ({ts})\n\n")
        f.write(f"**Skills:** {skills}  \n**Interests:** {interests}\n\n")
        for i, rec in enumerate(results, 1):
            f.write(f"## {i}. {rec['repo']} #{rec['issue_number']} — {rec['title']}\n")
            f.write(f"- **Match score:** {rec['score']:.0%}\n")
            f.write(f"- **Complexity:** {rec['difficulty']}\n")
            f.write(f"- **Stars:** {rec['stars']}\n")
            f.write(f"- **Why:** {rec['reasoning']}\n")
            f.write(f"- **Link:** {rec['url']}\n\n")
    print(f"Saved results to {path}")


def main():
    args = parse_args()
    skills = [s.strip() for s in args.skills.split(",") if s.strip()]
    interests = [i.strip() for i in args.interests.split(",") if i.strip()]

    if db.issue_count() == 0:
        print("DB is empty. Run: python crawler.py   then:   python embedder.py")
        return

    agent = ContributionAgent(skills, interests, target_difficulty=args.difficulty)
    results = agent.recommend(top_n=args.top)

    print_results(results, args.skills, args.interests)

    if args.save:
        save_results_md(results, args.skills, args.interests)


if __name__ == "__main__":
    main()