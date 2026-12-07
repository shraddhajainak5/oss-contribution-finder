# OSS Contribution Finder

An agentic system that discovers trending GitHub repositories, crawls their approachable issues,
embeds them semantically, and ranks them against your skills and interests — so you spend your
time contributing instead of manually searching through hundreds of repos.

## How it works

1. **Discover** (`crawler.py`) — queries GitHub's Search API for repos matching criteria
   (language, star count, recent activity) rather than reading from a fixed list, so the repo
   pool is genuinely dynamic between runs. Filters out non-code repos (curated lists, tutorials).
2. **Crawl** (`crawler.py`) — pulls "good first issue" / "help wanted" issues from each
   discovered repo, estimates difficulty with a lightweight heuristic, and stores everything in
   PostgreSQL. Uses exponential backoff for rate limits and caches recently-crawled issues to
   avoid redundant API calls.
3. **Embed** (`embedder.py`) — embeds each issue's title + body using a local
   sentence-transformers model. Also embeds your skills/interests into a single profile vector.
4. **Match** (`matcher.py`) — the agent. Scores every issue against your profile on four
   dimensions (semantic similarity, skill overlap, complexity fit, impact), ranks them, applies
   a per-repo diversity cap, and generates a grounded reasoning string per recommendation.
5. **Deliver** — via CLI (`finder.py`) or a FastAPI service (`api.py`).

## Setup

\`\`\`bash
git clone https://github.com/YOUR_USERNAME/oss-contribution-finder.git
cd oss-contribution-finder
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
cp .env.example .env            # add your GitHub token + Postgres credentials
\`\`\`

## Usage — CLI

\`\`\`bash
python crawler.py      # discover + crawl trending repos
python embedder.py     # embed everything crawled

python finder.py --skills "Python, Django, JavaScript" \
                  --interests "backend, web development" \
                  --difficulty Intermediate \
                  --top 15 \
                  --save
\`\`\`

## Usage — API

\`\`\`bash
uvicorn api:app --reload
\`\`\`

Then visit `http://127.0.0.1:8000/docs` for interactive API documentation.

## Tech stack

Python, GitHub API (PyGithub), Sentence-Transformers, PostgreSQL, FastAPI

## Results

- Repos discovered: 50+ (dynamically, via GitHub Search API)
- Issues crawled: ~100+ per run
- PRs submitted: _TBD_
- PRs merged: _TBD_

## Design notes / lessons learned

- Chose SQLite initially, migrated to PostgreSQL to match real-world infrastructure stacks.
- Added a repo-quality filter after discovering that popular "awesome list" / tutorial repos
  were crowding out genuine codebases in the recommendations, despite high star counts.
- Added a diversity cap after noticing a single popular repo could dominate the top 15 results.