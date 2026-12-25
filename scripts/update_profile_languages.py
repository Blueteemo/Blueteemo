#!/usr/bin/env python3
"""GitHub Linguist byte totals across public, active, non-fork repositories.

Uses the GitHub repository languages API; this is not personal authorship.
"""
import json
import math
import os
import html
import urllib.request
from pathlib import Path
from urllib.parse import quote

OWNER = "Blueteemo"
OUT = Path(".github/assets")
COLORS = {
    "Python": "#3572A5", "C": "#555555", "C++": "#f34b7d",
    "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "Swift": "#f05138", "Assembly": "#6e4c13",
    "Rust": "#dea584", "Go": "#00add8", "Java": "#b07219",
    "Kotlin": "#a97bff", "Shell": "#89e051", "Other": "#8b949e",
    "HTML": "#e34c26", "CSS": "#663399", "Lua": "#000080",
    "Objective-C": "#438eff", "Ruby": "#701516", "C#": "#178600",
}


def api(path):
    request = urllib.request.Request(
        "https://api.github.com/" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Blueteemo-profile-language-stats",
            **({"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"]}
               if os.environ.get("GITHUB_TOKEN") else {}),
        },
    )
    with urllib.request.urlopen(request, timeout=40) as response:
        return json.load(response)


def public_original_repositories():
    projects = []
    for page in range(1, 11):
        batch = api(f"users/{OWNER}/repos?type=owner&per_page=100&page={page}")
        if not isinstance(batch, list):
            raise RuntimeError("Unexpected GitHub repository listing response")
        for repo in batch:
            if repo.get("owner", {}).get("login", "").lower() != OWNER.lower():
                continue
            if any(repo.get(key) for key in ("private", "fork", "archived", "disabled")):
                continue
            if repo.get("default_branch"):
                projects.append(repo["name"])
        if len(batch) < 100:
            break
    else:
        raise RuntimeError("Repository listing exceeds 1,000 results")
    if not projects:
        raise RuntimeError("No public original repositories discovered")
    return sorted(set(projects), key=str.lower)


def measure(repo):
    path = f"repos/{quote(OWNER, safe='')}/{quote(repo, safe='')}/languages"
    data = api(path)
    if not isinstance(data, dict) or any(
        not isinstance(lang, str) or not isinstance(size, int)
        or isinstance(size, bool) or size < 0
        for lang, size in data.items()
    ):
        raise RuntimeError(f"Unexpected GitHub language response: {repo}")
    return {lang: size for lang, size in data.items() if size > 0}


def svg(totals, dark):
    ordered = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    visible = (ordered[:5] + [("Other", sum(n for _, n in ordered[5:]))]
               if len(ordered) > 6 else ordered)
    total = sum(totals.values())
    rows = math.ceil(len(visible) / 2)
    footer_y = 106 + 28 * rows
    height = footer_y + 16
    fg = "#9198a1" if dark else "#59636e"
    accent = "#b7a8df" if dark else "#625095"
    description = html.escape(", ".join(f"{lang} {100 * size / total:.2f}%" for lang, size in ordered))
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="360" height="{height}" viewBox="0 0 360 {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Most Used Languages</title>',
        f'<desc id="desc">GitHub Linguist language bytes for public active non-fork repositories. Not a measure of authorship. {description}.</desc>',
        '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}</style>',
        f'<text x="12" y="26" font-size="16" font-weight="600" fill="{accent}">Most Used Languages</text>',
        f'<text x="12" y="45" font-size="10.5" fill="{fg}">Public non-fork repositories</text>',
        '<defs><clipPath id="bar"><rect x="12" y="60" width="336" height="10" rx="5"/></clipPath></defs>',
        '<g clip-path="url(#bar)">',
    ]
    def color(lang):
        return ("#8b949e" if dark and lang == "C" else
                "#b69a6f" if dark and lang == "Assembly" else
                COLORS.get(lang, "#8b949e"))
    x = 12.0
    for lang, size in visible:
        width = 336 * size / total
        parts.append(f'<rect x="{x:.4f}" y="60" width="{width:.4f}" height="10" fill="{color(lang)}"/>')
        x += width
    parts.append('</g>')
    for i, (lang, size) in enumerate(visible):
        col, row = i % 2, i // 2
        cx, tx, px = (19, 32, 166) if col == 0 else (201, 214, 348)
        cy = 98 + row * 28
        parts.extend((
            f'<circle cx="{cx}" cy="{cy}" r="5" fill="{color(lang)}"/>',
            f'<text x="{tx}" y="{cy + 4}" font-size="13" fill="{fg}">{html.escape(lang)}</text>',
            f'<text x="{px}" y="{cy + 4}" font-size="13" font-weight="600" text-anchor="end" fill="{fg}">{100 * size / total:.2f}%</text>',
        ))
    parts.append(f'<text x="12" y="{footer_y}" font-size="10.5" fill="{fg}">Language bytes from GitHub Linguist</text>')
    parts.append('</svg>')
    return "\n".join(parts) + "\n"


def main():
    projects = public_original_repositories()
    totals = {}
    print(f"Selected {len(projects)} public non-fork repositories")
    for repo in projects:
        counts = measure(repo)
        print(f"{repo}: {counts}")
        for lang, size in counts.items():
            totals[lang] = totals.get(lang, 0) + size
    totals = {lang: size for lang, size in totals.items() if size > 0}
    if not totals:
        raise RuntimeError("No eligible source files found")
    # Obtain and render the whole dataset before replacing either committed card.
    # Any API failure leaves the existing pair untouched.
    cards = {("languages-dark.svg" if dark else "languages-light.svg"): svg(totals, dark)
             for dark in (False, True)}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, card in cards.items():
        (OUT / name).write_text(card, encoding="utf-8")
    print("Totals:", totals)


if __name__ == "__main__":
    main()
