#!/usr/bin/env python3
"""Redraw the "by the numbers" card with fresh numbers from GitHub.

Uses only the standard library. Run it from anywhere:

    GITHUB_TOKEN=... python3 scripts/update_stats.py

If GitHub can't be reached or sends something odd, it stops before changing any file.
"""

import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

USER = "kgdn"
REPO = "buffet"

# Mostly private commits, which the workflow's own token can't see: edit these by hand
COMMITS = "560+"
COMMITS_NOTE = "220+ in 2026"

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
ROOT = Path(__file__).resolve().parent.parent

THEMES = {
    "dark": {
        "background": "#1d1a2b",
        "border": "#3b3558",
        "text": "#e9e4f7",
        "muted": "#a79fc6",
        "accents": ["#f7d08a", "#9ad7e8", "#f5a3c7", "#a8dcb0"],
    },
    "light": {
        "background": "#fbf8ff",
        "border": "#d9cff0",
        "text": "#2c2545",
        "muted": "#6c6290",
        "accents": ["#9a6508", "#1f7489", "#b8326f", "#2c7a46"],
    },
}

# Pixel art, 9x9
STAR = """
....#....
....#....
...###...
#########
.#######.
..#####..
..#####..
.###.###.
.#.....#.
"""
FORK = """
##.....##
##.....##
.#.....#.
.#.....#.
..#####..
....#....
....#....
...###...
...###...
"""
COMMIT = """
....#....
....#....
...###...
..##.##..
..#...#..
..##.##..
...###...
....#....
....#....
"""
PULL_REQUEST = """
##...#...
##..##...
.#.######
.#..##..#
.#...#..#
.#......#
.#......#
##.....##
##.....##
"""

STYLE = (
    'text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,"DejaVu Sans Mono",monospace}'
    ".icon{animation:hop 2.4s steps(1) infinite}"
    "@keyframes hop{0%{transform:translateY(-4px)}12%{transform:none}}"
    "@media(prefers-reduced-motion:reduce){.icon{animation:none}}"
)


def get(path, **params):
    """Fetch a path from the GitHub API and return the parsed JSON."""
    url = f"{API}/{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": f"{USER}-profile-stats"}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        return json.load(response)


def merged_prs(extra=""):
    """Count the user's merged public pull requests."""
    query = f"type:pr is:public is:merged author:{USER} {extra}".strip()
    result = get("search/issues", q=query, per_page=1)
    if result["incomplete_results"]:
        raise SystemExit("GitHub's search timed out, so the card was left as it was")
    return int(result["total_count"])


def draw(theme, tiles, alt):
    """Return the card as an SVG."""
    parts = []
    for i, (icon, value, label, note) in enumerate(tiles):
        x, accent = 28 + i * 194, theme["accents"][i]
        if i:
            parts.append(f'<path d="M{x - 16} 34V134" stroke="{theme["border"]}" stroke-width="2"/>')
        pixels = "".join(
            f'<rect x="{x + column * 4}" y="{36 + row * 4}" width="4" height="4"/>'
            for row, line in enumerate(icon.split())
            for column, pixel in enumerate(line)
            if pixel == "#"
        )
        parts += [
            f'<g class="icon" style="animation-delay:{i * 0.3:.1f}s" fill="{accent}" shape-rendering="crispEdges">{pixels}</g>',
            f'<text x="{x + 48}" y="68" font-size="38" font-weight="700" fill="{accent}">{value}</text>',
            f'<text x="{x}" y="106" font-size="21" fill="{theme["text"]}">{label}</text>',
            f'<text x="{x}" y="132" font-size="18" fill="{theme["muted"]}">{note}</text>',
        ]
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 162" role="img" aria-label="{alt}">',
        f"<style>{STYLE}</style>",
        f'<rect x="1" y="1" width="798" height="160" rx="16" fill="{theme["background"]}" stroke="{theme["border"]}" stroke-width="2"/>',
        *parts,
        "</svg>\n",
    ])


def main():
    repo = get(f"repos/{USER}/{REPO}")
    stars, forks = int(repo["stargazers_count"]), int(repo["forks_count"])
    merged, for_others = merged_prs(), merged_prs(f"-user:{USER}")

    tiles = [
        (STAR, stars, "stars", f"on {REPO}"),
        (FORK, forks, "forks", f"of {REPO}"),
        (COMMIT, COMMITS, "commits", COMMITS_NOTE),
        (PULL_REQUEST, merged, "merged prs", f"{for_others} for others"),
    ]
    alt = (
        f"{stars} stars and {forks} forks on {REPO}, {COMMITS} commits including {COMMITS_NOTE}, "
        f"{merged} merged pull requests including {for_others} in other people's projects"
    )

    # Keep the README's description of the card in step with the picture
    readme = ROOT / "README.md"
    text, found = re.subn(
        r'(<img src="assets/stats/light\.svg"[^>]* alt=")[^"]*"',
        lambda match: f'{match[1]}{alt}"',
        readme.read_text(encoding="utf-8"),
    )
    if found != 1:
        raise SystemExit("Couldn't find the stats card in README.md")

    for name, theme in THEMES.items():
        (ROOT / "assets" / "stats" / f"{name}.svg").write_text(draw(theme, tiles, alt), encoding="utf-8")
    readme.write_text(text, encoding="utf-8")
    print(alt)


if __name__ == "__main__":
    main()
