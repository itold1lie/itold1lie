#!/usr/bin/env python3
"""Update stats in dark_mode.svg using the GitHub REST API."""

from __future__ import annotations

import calendar
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

USERNAME = "itold1lie"
SVG_PATH = Path(__file__).resolve().parent.parent / "dark_mode.svg"
FULL_LINE_WIDTH = 57
HALF_LINE_WIDTH = 26


def github_get(url: str, token: str | None) -> dict | list:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-profile-updater",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def format_uptime(created_at_iso: str, now: datetime | None = None) -> str:
    created = datetime.fromisoformat(created_at_iso.replace("Z", "+00:00"))
    now = now or datetime.now(timezone.utc)

    years = now.year - created.year
    months = now.month - created.month
    days = now.day - created.day

    if days < 0:
        months -= 1
        prev_month = now.month - 1 or 12
        prev_year = now.year if now.month > 1 else now.year - 1
        days += calendar.monthrange(prev_year, prev_month)[1]

    if months < 0:
        years -= 1
        months += 12

    def unit(val: int, name: str) -> str:
        return f"{val} {name}" if val == 1 else f"{val} {name}s"

    return f"{unit(years, 'year')}, {unit(months, 'month')}, {unit(days, 'day')}"


def fetch_stats(token: str | None) -> dict[str, str]:
    user = github_get(f"https://api.github.com/users/{USERNAME}", token)
    repos = github_get(
        f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner",
        token,
    )

    uptime = format_uptime(user["created_at"])
    location = (user.get("location") or "Earth").strip()
    public_repos = str(user.get("public_repos", 0))
    followers = str(user.get("followers", 0))
    stars = str(sum(r.get("stargazers_count", 0) for r in repos if not r.get("fork")))

    lang_counts = Counter(
        r["language"] for r in repos if not r.get("fork") and r.get("language")
    )
    top_langs = [lang for lang, _ in lang_counts.most_common(3)]
    languages = ", ".join(top_langs) if top_langs else "None"

    commits = "0"
    try:
        commit_search = github_get(
            f"https://api.github.com/search/commits?q=author:{USERNAME}",
            token,
        )
        commits = str(commit_search.get("total_count", 0))
    except urllib.error.HTTPError:
        pass

    return {
        "uptime": uptime,
        "location": location,
        "languages": languages,
        "repos": public_repos,
        "stars": stars,
        "commits": commits,
        "followers": followers,
    }


def make_dots(label: str, value: str, width: int) -> str:
    dots_len = max(1, width - len(label) - len(f" {value}"))
    return "." * dots_len


def replace_full_line(
    svg: str, label: str, value: str, width: int = FULL_LINE_WIDTH
) -> str:
    dots = make_dots(label, value, width)
    safe_val = escape(f" {value}")
    pattern = re.compile(
        rf'(<tspan fill="#ffa657">{re.escape(label)}</tspan>'
        rf'<tspan fill="#484f58">)\.+(</tspan>'
        rf'<tspan fill="#c9d1d9">)[^<]*(</tspan>)'
    )
    return pattern.sub(rf"\g<1>{dots}\g<2>{safe_val}\g<3>", svg, count=1)


def replace_half_stat(
    svg: str, label: str, value: str, width: int = HALF_LINE_WIDTH
) -> str:
    dots = make_dots(label, value, width)
    safe_val = escape(f" {value}")
    pattern = re.compile(
        rf'(<tspan fill="#ffa657">{re.escape(label)}</tspan>'
        rf'<tspan fill="#484f58">)\.+(</tspan>'
        rf'<tspan fill="#79c0ff">)[^<]*(</tspan>)'
    )
    return pattern.sub(rf"\g<1>{dots}\g<2>{safe_val}\g<3>", svg, count=1)


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN")
    stats = fetch_stats(token)

    svg = SVG_PATH.read_text(encoding="utf-8")
    svg = replace_full_line(svg, ". Uptime: ", stats["uptime"])
    svg = replace_full_line(svg, ". Location: ", stats["location"])
    svg = replace_full_line(svg, ". Languages: ", stats["languages"])
    svg = replace_half_stat(svg, ". Repos: ", stats["repos"])
    svg = replace_half_stat(svg, ". Stars: ", stats["stars"])
    svg = replace_half_stat(svg, ". Commits: ", stats["commits"])
    svg = replace_half_stat(svg, ". Followers: ", stats["followers"])

    SVG_PATH.write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
