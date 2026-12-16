"""Fail the workflow if a download refresh changed anything outside the statistics."""

import sys
from pathlib import Path

from update_hf_downloads import (
    PROFILE_BLOCKS,
    TOTAL_END,
    TOTAL_START,
    replace_stats_block,
)


def layout(readme: str) -> str:
    for _, start, end in PROFILE_BLOCKS:
        readme = replace_stats_block(readme, start, end, "")
    return replace_stats_block(readme, TOTAL_START, TOTAL_END, "")


if __name__ == "__main__":
    original = sys.stdin.read()
    updated = Path("README.md").read_text(encoding="utf-8")
    if layout(original) != layout(updated):
        sys.exit("Unexpected README changes outside the download rows or total.")
