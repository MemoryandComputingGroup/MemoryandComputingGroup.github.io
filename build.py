#!/usr/bin/env python3
"""Build the static site into dist/ with optional GA4 injection and asset versioning."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DRAFT_PAGES = {
    "news-group-update.html",
    "news-opportunity-update.html",
    "news-publication-update.html",
}


def build(project_root):
    output_root = project_root / "dist"
    if output_root.exists():
        shutil.rmtree(output_root)
    output_root.mkdir(parents=True)

    # Flatten categorized source pages into the existing public URLs.
    pages = [page for page in project_root.glob("*.html") if page.is_file()]
    pages_dir = project_root / "pages"
    if pages_dir.is_dir():
        pages.extend(page for page in pages_dir.rglob("*.html") if page.is_file())
    pages = [page for page in pages if page.name not in DRAFT_PAGES]

    seen = set()
    for page in pages:
        key = page.name.lower()
        if key in seen:
            raise ValueError(f"Duplicate page name: {page.name}. Public page names must be unique.")
        seen.add(key)
        shutil.copy2(page, output_root / page.name)

    measurement_id = os.environ.get("GA4_MEASUREMENT_ID", "")
    if measurement_id:
        if not re.fullmatch(r"G-[A-Z0-9]+", measurement_id):
            raise ValueError("GA4_MEASUREMENT_ID must be a valid G- measurement ID.")

        google_tag = (
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={measurement_id}"></script>\n'
            "<script>\n"
            "  window.dataLayer = window.dataLayer || [];\n"
            "  function gtag(){dataLayer.push(arguments);}\n"
            "  gtag('js', new Date());\n"
            f"  gtag('config', '{measurement_id}');\n"
            "</script>"
        )

        for page in sorted(output_root.glob("*.html")):
            if not page.is_file():
                continue
            with page.open("r", encoding="utf-8", newline="") as handle:
                html = handle.read()
            if "<head>" not in html:
                raise ValueError(f"Missing head element in {page.name}.")
            html = html.replace("<head>", f"<head>\n{google_tag}")
            with page.open("w", encoding="utf-8", newline="") as handle:
                handle.write(html)

    ignore = shutil.ignore_patterns(".DS_Store")
    shutil.copytree(project_root / "assets", output_root / "assets", ignore=ignore)
    shutil.copytree(project_root / "src", output_root / "src", ignore=ignore)

    # Give every local asset URL a content-based version in the deployment copy.
    result = subprocess.run(
        [sys.executable, str(project_root / "version_site_assets.py"), str(output_root)],
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("Asset versioning failed.")

    return output_root


def main():
    project_root = Path(__file__).resolve().parent
    output_root = build(project_root)
    print(f"Static site prepared in {output_root}")


if __name__ == "__main__":
    main()
