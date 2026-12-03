#!/usr/bin/env python3
"""Update all-time Hugging Face download counts in the GitHub profile README."""

import json
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PROFILE_BLOCKS = (
    ("biscet", "<!-- HF_ALL_TIME_DOWNLOADS:START -->", "<!-- HF_ALL_TIME_DOWNLOADS:END -->"),
    ("oboro-ai", "<!-- OBORO_ALL_TIME_DOWNLOADS:START -->", "<!-- OBORO_ALL_TIME_DOWNLOADS:END -->"),
)
TOTAL_START = "<!-- HF_TOTAL_DOWNLOADS:START -->"
TOTAL_END = "<!-- HF_TOTAL_DOWNLOADS:END -->"
EXPERIMENTAL_MODELS = {
    "biscet/GLM-5.3-Flash-34B-A17B",
    "biscet/GLM-5.3-Flash-34B-A17B-Utility",
}


def fetch_page(url: str) -> tuple[list[dict], str | None]:
    """Fetch one public Hub API page and its next-page URL."""
    request = Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "biscet-github-readme-stats/1.0",
    })
    for attempt in range(3):
        try:
            with urlopen(request, timeout=20) as response:
                next_page = re.search(r'<([^>]+)>;\s*rel="next"', response.headers.get("Link", ""))
                return json.load(response), next_page[1] if next_page else None
        except (HTTPError, URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)

    raise RuntimeError(f"Unable to retrieve {url}")


def fetch_downloads(owner: str, kind: str) -> dict[str, int]:
    """Collect all-time downloads by repository ID across all catalog pages."""
    query = urlencode({"author": owner, "expand": "downloadsAllTime", "limit": 100})
    url = f"https://huggingface.co/api/{kind}?{query}"
    counts = {}

    while url:
        repositories, url = fetch_page(url)
        for repo in repositories:
            repo_id = repo["id"]
            count = repo.get("downloadsAllTime")
            if type(count) is not int or count < 0:
                raise ValueError(f"Missing or invalid downloadsAllTime for {repo_id}")
            counts[repo_id] = count

    return counts


def linked_count(name: str, url: str, total: int) -> str:
    unit = "download" if total == 1 else "downloads"
    return f"[{name}]({url}) ({total:,} {unit})"


def replace_stats_block(readme: str, start: str, end: str, lines: list[str]) -> str:
    """Replace one marked statistics block, preserving the rest of the README."""
    if readme.count(start) != 1 or readme.count(end) != 1:
        raise ValueError(f"Expected exactly one download statistics block: {start}")
    if readme.index(start) >= readme.index(end):
        raise ValueError(f"Download statistics markers are out of order: {start}")

    before, remainder = readme.split(start, 1)
    _, after = remainder.split(end, 1)
    block = "\n".join([start, *lines, end])
    return before + block + after


def main() -> None:
    readme = Path("README.md")
    original = readme.read_text(encoding="utf-8")
    updated = original
    total_downloads = 0

    for owner, start, end in PROFILE_BLOCKS:
        groups = {"experiments": [], "models": [], "datasets": []}
        for kind in ("models", "datasets"):
            counts = fetch_downloads(owner, kind)
            base_url = "https://huggingface.co" if kind == "models" else "https://huggingface.co/datasets"

            for repo_id, count in sorted(counts.items()):
                name = repo_id.split("/", 1)[1]
                group = "experiments" if kind == "models" and repo_id in EXPERIMENTAL_MODELS else kind
                groups[group].append(linked_count(name, f"{base_url}/{repo_id}", count))
                print(f"{kind}/{repo_id}: {count:,} all-time downloads")

            total_downloads += sum(counts.values())

        lines = [
            f"- **{group.title()}:** " + " · ".join(links) + "."
            for group, links in groups.items() if links
        ]
        updated = replace_stats_block(updated, start, end, lines)

    updated = replace_stats_block(updated, TOTAL_START, TOTAL_END, [
        (
            f"**Total model & dataset downloads: {total_downloads:,} all-time** "
            "across [biscet](https://huggingface.co/biscet) "
            "and [Oboro AI](https://huggingface.co/oboro-ai)."
        ),
    ])

    if updated != original:
        readme.write_text(updated, encoding="utf-8")
        print("README download statistics updated")
    else:
        print("README download statistics unchanged")

    print(f"Total models & datasets: {total_downloads:,} all-time downloads")


if __name__ == "__main__":
    main()
