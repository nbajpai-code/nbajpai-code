#!/usr/bin/env python3
"""
Auto-update profile README.md safely without clobbering curated sections.

Updates three explicit marker blocks:
  - <!-- FEATURED_CARDS:START --> ... <!-- FEATURED_CARDS:END -->
  - <!-- RECENT_REPOS:START -->   ... <!-- RECENT_REPOS:END -->
  - <!-- LAST_UPDATED:START -->   ... <!-- LAST_UPDATED:END -->
"""

from __future__ import annotations

from datetime import datetime, timezone
import os
import re
import requests

USERNAME = "nbajpai-code"

# Curated flagship repositories (order preserved in the 2x3 pin grid)
FEATURED_REPOS = [
    "agenticSOC",
    "evalFrameworks",
    "my-starred-repos",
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


def build_featured_cards(repos_by_name: dict[str, dict]) -> str:
    """Render the curated 2-column grid of github-readme-stats pin cards."""
    selected = [name for name in FEATURED_REPOS if name in repos_by_name]
    if not selected:
        selected = list(repos_by_name.keys())[:6]

    cards = [
        f"[![{name}](https://github-readme-stats.vercel.app/api/pin/"
        f"?username={USERNAME}&repo={name}&theme=tokyonight&hide_border=true)]"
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
        if r["name"] not in EXCLUDED_FROM_RECENT and (r.get("description") or r["name"] in FEATURED_REPOS)
    ]
    candidates.sort(key=lambda r: r.get("pushed_at") or r.get("updated_at") or "", reverse=True)

    lines = [
        "| Repository | Description | Language | Stars | Updated |",
        "| :--- | :--- | :---: | :---: | :---: |",
    ]
    for repo in candidates[:limit]:
        name = repo["name"]
        desc = (repo.get("description") or "Technical repository").replace("|", "\\|").strip()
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
    readme = replace_section(readme, "LAST_UPDATED", f"*Last auto-updated: {timestamp}*")

    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(readme)

    print(f"Updated {readme_path} ({len(repos)} active public repos) at {timestamp}")


if __name__ == "__main__":
    update_readme()
