#!/usr/bin/env python3
"""Update About Us content/excerpt; leave About the Author unchanged."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wp_agent import (  # noqa: E402
    ROOT,
    WPAgentError,
    emit,
    fetch_page,
    find_page_by_slug,
    load_env_file,
    request,
    site_base,
    update_page,
)

CONTENT = Path(__file__).resolve().parent / "content" / "about-us.html"
NOTE = ROOT / "audit" / "about-us-update.md"
EXCERPT = (
    "EngenderBooks publishes practical professional books for engineers and technical "
    "leaders, with editorial standards covering accuracy, clarity, and production quality."
)
AUTHOR_MARKERS = (
    "Saleh Omeir is the founder",
    "Project Management Professional (PMP)",
    "HIRED FOR RESULTS",
)


def http_get(url: str) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": "EngenderBooksWPAgent/1.0", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=30) as response:
        return response.status, response.read().decode("utf-8", "replace")


def flush_cache() -> dict:
    try:
        return {"ok": True, "result": request("POST", f"{site_base()}/wp-json/wp-super-cache/v1/cache", body={})}
    except WPAgentError as exc:
        return {"ok": False, "status": exc.status, "error": str(exc)}


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "actions": [], "errors": []}
    try:
        page = find_page_by_slug("about-us") or fetch_page(941)
        page_id = int(page["id"])
        html = CONTENT.read_text(encoding="utf-8")
        author_before = fetch_page(99)
        author_raw_before = ((author_before.get("content") or {}).get("raw") or "")

        update = update_page(page_id, content=html, excerpt=EXCERPT, dry_run=False)
        templated = request(
            "POST",
            f"{site_base()}/wp-json/wp/v2/pages/{page_id}",
            body={"template": "page-no-title"},
        )
        report["actions"].append(
            {
                "target": "about_us",
                "id": page_id,
                "ok": update.get("ok"),
                "history_file": update.get("history_file"),
                "template": templated.get("template"),
            }
        )

        after = fetch_page(page_id)
        raw = ((after.get("content") or {}).get("raw") or "")
        excerpt = ((after.get("excerpt") or {}).get("raw") or "")
        author_after = fetch_page(99)
        author_raw = ((author_after.get("content") or {}).get("raw") or "")

        cache = flush_cache()
        live_status, live_html = http_get("https://engenderbooks.com/about-us/")
        author_status, author_html = http_get("https://engenderbooks.com/contact/about-the-author/")

        about_ok = (
            "about-us-container" in raw
            and "What We Publish" in raw
            and "How to Reach Us" in raw
            and "intro-lead" in raw
            and "border-left: 4px solid #c9a961" not in raw
            and EXCERPT in excerpt
        )
        author_ok = author_raw == author_raw_before and all(m in author_raw for m in AUTHOR_MARKERS)

        report["verify"] = {
            "about_rest_ok": about_ok,
            "about_live_http": live_status,
            "about_live_has_container": "about-us-container" in live_html,
            "about_live_has_h1": "<h1>About EngenderBooks</h1>" in live_html
            or ">About EngenderBooks</h1>" in live_html,
            "about_unstyled_headings": "<h2>Mission</h2>" in live_html
            or ">Mission</h2>" in live_html,
            "author_unchanged": author_ok,
            "author_live_http": author_status,
            "author_live_has_bio": "Saleh Omeir is the founder" in author_html,
            "cache": cache,
        }
        NOTE.write_text(
            "\n".join(
                [
                    "# About Us update",
                    "",
                    f"- Applied: {datetime.now(timezone.utc).isoformat()}",
                    f"- Page: {page_id} `{after.get('link')}`",
                    f"- Rollback: `{update.get('history_file')}`",
                    f"- Excerpt set. About the Author (99) unchanged: {author_ok}",
                    f"- Super Cache: {cache}",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        report["ok"] = (
            update.get("ok")
            and about_ok
            and live_status == 200
            and "about-us-container" in live_html
            and author_ok
            and author_status == 200
        )
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc)})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
