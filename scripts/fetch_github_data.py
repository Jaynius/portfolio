#!/usr/bin/env python3
"""Build-time GitHub data fetcher for the Bramwel portfolio site.

Regenerates data/github-data.json with real public GitHub data for Jaynius:
  - user profile stats (GraphQL contributionsCollection + user fields)
  - contribution calendar (53 weeks, as returned by GitHub)
  - metadata for the featured repos

Auth model: uses the `gh` CLI's stored credentials AT BUILD TIME ONLY.
No token is ever written into the output JSON or shipped to the browser.
The site consumes data/github-data.json as a static file (safe public data).
Client-side rendering + optional live refresh: data/github.js.

Usage:  python3 scripts/fetch_github_data.py   (from the site/ directory)
Requires: gh (authenticated), python3.
"""
import json
import subprocess
import sys
import datetime
from pathlib import Path

LOGIN = "Jaynius"
FEATURED = [
    "vendapay",
    "everyday-ai-hq",
    "online-matatu",
    "sweep-signal-pro",
    "streamly-share",
    "vendapay-gateway",
]

QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    bio
    location
    avatarUrl
    createdAt
    followers { totalCount }
    following { totalCount }
    repositories { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays { date contributionCount contributionLevel }
        }
      }
      contributionYears
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalPullRequestReviewContributions
    }
  }
}
"""

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def main():
    out_path = Path(__file__).resolve().parent.parent / "data" / "github-data.json"

    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN}})
    p = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"],
        input=body, capture_output=True, text=True,
    )
    if p.returncode != 0:
        sys.exit("gh graphql failed: " + p.stderr.strip()[:400])
    payload = json.loads(p.stdout)
    user = (payload.get("data") or {}).get("user")
    if not user:
        sys.exit("graphql returned no user: " + json.dumps(payload.get("errors") or payload)[:400])
    cc = user.get("contributionsCollection") or {}
    cal = cc.get("contributionCalendar")
    if not cal or not cal.get("weeks"):
        sys.exit("contributionCalendar missing or empty — refusing to write a broken snapshot: "
                 + json.dumps({k: cc.get(k) for k in ("contributionYears", "totalCommitContributions")})[:200])

    p = subprocess.run(
        ["gh", "api", f"users/{LOGIN}", "--jq", ".public_repos"],
        capture_output=True, text=True,
    )
    public_repos = user["repositories"]["totalCount"]
    if p.returncode == 0 and p.stdout.strip().isdigit():
        public_repos = int(p.stdout.strip())  # REST count matches the profile badge

    repos = []
    for name in FEATURED:
        p = subprocess.run(
            ["gh", "api", f"repos/{LOGIN}/{name}"],
            capture_output=True, text=True,
        )
        if p.returncode != 0:
            print(f"warn: could not fetch {name}: {p.stderr.strip()[:120]}", file=sys.stderr)
            continue
        r = json.loads(p.stdout)
        repos.append({
            "name": r["name"],
            "url": r["html_url"],
            "description": r.get("description"),
            "language": r.get("language"),
            "stars": r.get("stargazers_count", 0),
            "forks": r.get("forks_count", 0),
            "homepage": r.get("homepage"),
            "topics": r.get("topics") or [],
            "pushedAt": r.get("pushed_at"),
        })

    data = {
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "source": "GitHub public API via gh CLI at build time (no client-side token)",
        "user": {
            "login": user["login"],
            "name": user["name"],
            "bio": user["bio"],
            "location": user["location"],
            "avatarUrl": user["avatarUrl"],
            "createdAt": user["createdAt"],
            "followers": user["followers"]["totalCount"],
            "following": user["following"]["totalCount"],
            "publicRepos": public_repos,
        },
        "activity": {
            "totalContributions": cal["totalContributions"],
            "years": cc["contributionYears"],
            "breakdown": {
                "commits": cc["totalCommitContributions"],
                "pullRequests": cc["totalPullRequestContributions"],
                "issues": cc["totalIssueContributions"],
                "reviews": cc["totalPullRequestReviewContributions"],
            },
            "weeks": [
                [
                    {
                        "date": d["date"],
                        "count": d["contributionCount"],
                        "level": LEVEL_MAP.get(d["contributionLevel"], 0),
                    }
                    for d in week["contributionDays"]
                ]
                for week in cal["weeks"]
            ],
        },
        "repos": repos,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, indent=1) + "\n")
    total = data["activity"]["totalContributions"]
    print(f"wrote {out_path} ({out_path.stat().st_size} bytes); contributions(last yr)={total}; repos={len(repos)}")


if __name__ == "__main__":
    main()
