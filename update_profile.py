#!/usr/bin/env python3
"""
Auto-update profile README.md safely without clobbering curated sections.

Updates four explicit marker blocks:
  - <!-- FEATURED_CARDS:START -->  ... <!-- FEATURED_CARDS:END -->
  - <!-- QUEST_TO_A_PLUS:START --> ... <!-- QUEST_TO_A_PLUS:END -->
  - <!-- RECENT_REPOS:START -->    ... <!-- RECENT_REPOS:END -->
  - <!-- LAST_UPDATED:START -->    ... <!-- LAST_UPDATED:END -->
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import os
import re
import requests

USERNAME = "nbajpai-code"

# Curated flagship repositories (order preserved in the 2x3 pin grid)
FEATURED_REPOS = [
    "agenticSOC",
    "evalFrameworks",
    "aws-emulator-studio",
    "tb",
    "network-lab-automation",
    "dbdops",
]

# Repos to exclude from the "Recently Active" public showcase table
EXCLUDED_FROM_RECENT = {
    USERNAME,
    "rug_cleaning",
    "sg",
    "pt",
    "si",
    "ss",
    "lf",
    "ho",
    "sl",
    "td",
    "ts",
    "interesting",
    "walmart",
    "vc",
    "ma",
    "bm",
    "tc",
    "content",
    "edu",
    "jobs",
    "books",
    "br",
    "tn",
    "r",
    "caco-f",
}

# Exact github-readme-stats calculateRank.js thresholds & labels
RANK_THRESHOLDS = [1.0, 12.5, 25.0, 37.5, 50.0, 62.5, 75.0, 87.5, 100.0]
RANK_LEVELS = ["S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C"]

# Balanced A+ target profile (produces ~87.8% score / Top 12.2% -> A+)
A_PLUS_TARGETS = {
    "stars": 130,
    "prs": 200,
    "commits": 1200,
    "reviews": 15,
    "issues": 100,
    "followers": 350,
}


@dataclass(frozen=True)
class ProfileStats:
    commits: int
    prs: int
    issues: int
    reviews: int
    stars: int
    followers: int


@dataclass(frozen=True)
class RankResult:
    level: str
    score_pct: float
    top_percentile: float
    breakdown: dict[str, tuple[float, float]]  # metric -> (current_pts, max_pts)


def exponential_cdf(x: float) -> float:
    return 1.0 - (2.0 ** (-x))


def log_normal_cdf(x: float) -> float:
    return x / (1.0 + x)


def calculate_rank(stats: ProfileStats, all_commits: bool = False) -> RankResult:
    """Compute exact github-readme-stats letter grade, score (%), and top percentile."""
    commits_median = 1000.0 if all_commits else 250.0
    weights = {
        "stars": (4.0, log_normal_cdf(stats.stars / 50.0)),
        "prs": (3.0, exponential_cdf(stats.prs / 50.0)),
        "commits": (2.0, exponential_cdf(stats.commits / commits_median)),
        "reviews": (1.0, exponential_cdf(stats.reviews / 2.0)),
        "issues": (1.0, exponential_cdf(stats.issues / 25.0)),
        "followers": (1.0, log_normal_cdf(stats.followers / 10.0)),
    }
    total_weight = sum(w for w, _ in weights.values())
    score = sum(w * cdf for w, cdf in weights.values()) / total_weight
    score_pct = score * 100.0
    top_percentile = (1.0 - score) * 100.0

    level = RANK_LEVELS[-1]
    for threshold, label in zip(RANK_THRESHOLDS, RANK_LEVELS):
        if top_percentile <= threshold:
            level = label
            break

    breakdown = {
        k: (w * cdf / total_weight * 100.0, w / total_weight * 100.0)
        for k, (w, cdf) in weights.items()
    }
    return RankResult(
        level=level,
        score_pct=score_pct,
        top_percentile=top_percentile,
        breakdown=breakdown,
    )


def render_progress_bar(current: float, target: float, width: int = 20) -> str:
    ratio = max(0.0, min(1.0, current / target if target > 0 else 1.0))
    filled = round(ratio * width)
    return "█" * filled + "░" * (width - filled)


def build_quest_tracker(stats: ProfileStats) -> str:
    """Render the live Quest to A+ Markdown progress block."""
    rank = calculate_rank(stats, all_commits=False)
    target_score = 87.5  # A+ boundary (Top 12.5%)
    pct_of_goal = min(100.0, (rank.score_pct / target_score) * 100.0)
    bar = render_progress_bar(rank.score_pct, target_score, width=20)

    # Determine next rank milestone
    idx = RANK_LEVELS.index(rank.level)
    if idx <= 1:
        milestone_note = "🎉 **A+ Achieved!**"
    else:
        next_level = RANK_LEVELS[idx - 1]
        next_score = 100.0 - RANK_THRESHOLDS[idx - 1]
        gap = max(0.0, next_score - rank.score_pct)
        milestone_note = f"Next milestone: **`{next_level}`** (`+{gap:.1f}%` to go)"

    rows = [
        ("⭐ Stars", "stars", stats.stars, A_PLUS_TARGETS["stars"]),
        ("🔀 Pull Requests", "prs", stats.prs, A_PLUS_TARGETS["prs"]),
        ("💻 Commits (1yr)", "commits", stats.commits, A_PLUS_TARGETS["commits"]),
        ("👀 PR Reviews", "reviews", stats.reviews, A_PLUS_TARGETS["reviews"]),
        ("🐛 Issues", "issues", stats.issues, A_PLUS_TARGETS["issues"]),
        ("👥 Followers", "followers", stats.followers, A_PLUS_TARGETS["followers"]),
    ]

    lines = [
        f"**Current Rank: `{rank.level}`** (`{rank.score_pct:.1f}%` score · Top `{rank.top_percentile:.1f}%`) · {milestone_note}",
        "",
        f"`[{bar}]` **{pct_of_goal:.1f}%** toward **`A+`** (`87.5%` score / Top `12.5%`)",
        "",
        "| Metric | Weight | Current | A+ Target | Score Contribution | Status |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]

    for label, key, cur, target in rows:
        cur_pts, max_pts = rank.breakdown[key]
        weight_pct = max_pts
        if cur >= target:
            status = "✅ Maxed / On Target"
        elif cur / target >= 0.5:
            status = "🟡 In Progress"
        else:
            status = "🎯 Focus Area"
        lines.append(
            f"| {label} | {weight_pct:.1f}% | `{cur:,}` | `{target:,}` | `{cur_pts:.2f}% / {max_pts:.2f}%` | {status} |"
        )

    return "\n".join(lines)


def fetch_repositories(username: str, token: str | None = None) -> list[dict]:
    """Fetch all public non-fork, non-archived repositories for the user."""
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    repos: list[dict] = []
    page = 1

    while True:
        url = (
            f"https://api.github.com/users/{username}/repos"
            f"?page={page}&per_page=100&sort=pushed&type=owner"
        )
        response = requests.get(url, headers=headers, timeout=30)
        if response.status_code != 200:
            raise RuntimeError(
                f"GitHub API error {response.status_code}: {response.text[:200]}"
            )

        page_repos = response.json()
        if not page_repos:
            break

        repos.extend(page_repos)
        page += 1

    return [r for r in repos if not r.get("fork") and not r.get("archived")]


def fetch_profile_stats(
    username: str, repos: list[dict], token: str | None = None
) -> ProfileStats | None:
    """Fetch live GraphQL stats needed for the Quest to A+ rank calculator."""
    if not token:
        return None

    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        pullRequests { totalCount }
        issues { totalCount }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestReviewContributions
        }
      }
    }
    """
    response = requests.post(
        "https://api.github.com/graphql",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        },
        json={"query": query, "variables": {"login": username}},
        timeout=30,
    )
    if response.status_code != 200:
        print(f"Warning: GraphQL stats query failed ({response.status_code}); skipping tracker update.")
        return None

    payload = response.json()
    user = (payload.get("data") or {}).get("user")
    if not user:
        print("Warning: GraphQL returned no user data; skipping tracker update.")
        return None

    contrib = user.get("contributionsCollection") or {}
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)

    return ProfileStats(
        commits=int(contrib.get("totalCommitContributions", 0)),
        prs=int((user.get("pullRequests") or {}).get("totalCount", 0)),
        issues=int((user.get("issues") or {}).get("totalCount", 0)),
        reviews=int(contrib.get("totalPullRequestReviewContributions", 0)),
        stars=total_stars,
        followers=int((user.get("followers") or {}).get("totalCount", 0)),
    )


def build_featured_cards(repos_by_name: dict[str, dict]) -> str:
    """Render the curated 2-column grid of github-readme-stats pin cards."""
    selected = [name for name in FEATURED_REPOS if name in repos_by_name]
    if not selected:
        selected = list(repos_by_name.keys())[:6]

    cards = [
        f"[![{name}](https://github-readme-stats.vercel.app/api/pin/"
        f"?username={USERNAME}&repo={name}&title_color=E3B341&icon_color=58A6FF"
        f"&text_color=8B949E&bg_color=00000000&border_color=30363D)]"
        f"(https://github.com/{USERNAME}/{name})"
        for name in selected
    ]

    rows = []
    for i in range(0, len(cards), 2):
        rows.append("\n".join(cards[i : i + 2]))

    return '<div align="center">\n\n' + "\n\n".join(rows) + "\n\n</div>"


def build_recent_table(repos: list[dict], limit: int = 5) -> str:
    """Render a compact Markdown table of recently active technical repos."""
    candidates = [
        r
        for r in repos
        if r["name"] not in EXCLUDED_FROM_RECENT
        and (r.get("description") or r["name"] in FEATURED_REPOS)
    ]
    candidates.sort(
        key=lambda r: r.get("pushed_at") or r.get("updated_at") or "", reverse=True
    )

    lines = [
        "| Repository | Description | Language | Stars | Updated |",
        "| :--- | :--- | :---: | :---: | :---: |",
    ]
    for repo in candidates[:limit]:
        name = repo["name"]
        desc = (
            (repo.get("description") or "Technical repository")
            .replace("|", "\\|")
            .strip()
        )
        if len(desc) > 95:
            desc = desc[:92].rstrip() + "..."
        lang = repo.get("language") or "Docs"
        stars = repo.get("stargazers_count", 0)
        updated = (repo.get("pushed_at") or repo.get("updated_at") or "")[:10]
        lines.append(
            f"| **[{name}](https://github.com/{USERNAME}/{name})** | {desc} | {lang} | {stars} | {updated} |"
        )

    return "\n".join(lines)


def replace_section(content: str, marker: str, replacement: str) -> str:
    """Replace content between <!-- MARKER:START --> and <!-- MARKER:END -->."""
    pattern = rf"(<!-- {marker}:START -->\n)(.*?)(\n<!-- {marker}:END -->)"
    if not re.search(pattern, content, flags=re.DOTALL):
        raise ValueError(f"Marker block '{marker}' not found in README.md")
    return re.sub(
        pattern,
        lambda m: f"{m.group(1)}{replacement}{m.group(3)}",
        content,
        flags=re.DOTALL,
    )


def update_readme(readme_path: str = "README.md") -> None:
    token = os.environ.get("GITHUB_TOKEN")
    repos = fetch_repositories(USERNAME, token)
    repos_by_name = {r["name"]: r for r in repos}

    with open(readme_path, "r", encoding="utf-8") as f:
        readme = f.read()

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    readme = replace_section(readme, "FEATURED_CARDS", build_featured_cards(repos_by_name))
    readme = replace_section(readme, "RECENT_REPOS", build_recent_table(repos, limit=5))

    stats = fetch_profile_stats(USERNAME, repos, token)
    if stats is not None and "<!-- QUEST_TO_A_PLUS:START -->" in readme:
        readme = replace_section(readme, "QUEST_TO_A_PLUS", build_quest_tracker(stats))

    readme = replace_section(readme, "LAST_UPDATED", f"*Last auto-updated: {timestamp}*")

    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(readme)

    print(f"Updated {readme_path} ({len(repos)} active public repos) at {timestamp}")


if __name__ == "__main__":
    update_readme()
