"""Assemble the same static files for local preview and GitHub Pages."""

import shutil
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    output = root / "_site"
    if output.exists():
        shutil.rmtree(output)
    shutil.copytree(root / "site", output)
    for figure in ("cooke-case.svg", "diagnosis-flow.svg"):
        shutil.copy2(root / "docs" / figure, output)


if __name__ == "__main__":
    main()
