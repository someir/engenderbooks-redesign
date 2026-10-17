#!/usr/bin/env python3
"""Deploy design/homepage-modern.html to WordPress homepage (page ID 8)."""

from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wp_agent import (  # noqa: E402
    ROOT,
    WPAgentError,
    emit,
    fetch_page,
    history_path,
    load_env_file,
    snapshot_page,
    update_page,
    write_history,
    site_base,
)

CONTENT = Path(__file__).resolve().parent / "content" / "home-modern.html"
DEPLOY_NOTE = ROOT / "audit" / "homepage-modern-deploy.md"
PAGE_ID = 8
LIVE_URL = "https://engenderbooks.com/"


def http_get(url: str) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": "EngenderBooksWPAgent/1.0", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=30) as response:
        return response.status, response.read().decode("utf-8", "replace")


def snapshot_homepage() -> dict:
    before = fetch_page(PAGE_ID)
    path = history_path(PAGE_ID, "homepage-modern-predeploy")
    payload = {
        "action": "homepage_modern_predeploy_snapshot",
        "page_id": PAGE_ID,
        "site": site_base(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "before": snapshot_page(before),
        "restore": f"python3 code/wp_agent.py restore --log {path.relative_to(ROOT)} --yes",
        "note": "Full homepage snapshot taken before deploying the modern landing design.",
    }
    write_history(path, payload)
    return {
        "target": "predeploy_snapshot",
        "ok": True,
        "page_id": PAGE_ID,
        "title": (before.get("title") or {}).get("raw"),
        "content_chars": len(((before.get("content") or {}).get("raw") or "")),
        "modified_before": before.get("modified"),
        "history_file": str(path.relative_to(ROOT)),
        "restore_command": payload["restore"],
    }


def write_deploy_note(snapshot: dict, update: dict, live: dict) -> None:
    DEPLOY_NOTE.write_text(
        "\n".join(
            [
                "# Homepage modern design deploy",
                "",
                f"- Deployed: {datetime.now(timezone.utc).isoformat()}",
                f"- Target: page ID {PAGE_ID} ({LIVE_URL})",
                f"- Source mockup: `design/homepage-modern.html`",
                f"- Gutenberg content: `code/content/home-modern.html`",
                f"- Rollback snapshot (gitignored JSON): `{snapshot.get('history_file')}`",
                f"- Update log (gitignored JSON): `{update.get('history_file')}`",
                f"- Restore: `{snapshot.get('restore_command')}`",
                f"- Live HTTP: {live.get('http_status')}",
                "",
                "History JSON is gitignored. Use the restore command above if the live homepage must be rolled back.",
                "",
            ]
        ),
        encoding="utf-8",
    )


def verify_live() -> dict:
    status, html = http_get(f"{LIVE_URL}?eb_verify={int(time.time())}")
    body = html.split("<body", 1)[-1] if "<body" in html else html
    h2s = [
        re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()
        for h in re.findall(r"<h2[^>]*>(.*?)</h2>", html, re.I | re.S)
    ]
    ads = re.findall(r'<script[^>]+src=["\']([^"\']*adsbygoogle\.js[^"\']*)["\']', html, re.I)
    return {
        "http_status": status,
        "has_headline": "Bring Your Book to Life" in html,
        "has_featured_books": any("Featured Books" in h for h in h2s),
        "has_publishing_services": any("Publishing Services" in h for h in h2s),
        "has_about_publisher": any("About the Publisher" in h for h in h2s) or "About the Publisher" in html,
        "has_saleh_credentials": "Saleh Omeir, PMP, PMI-RMP" in html,
        "has_editing_card": "Editing" in html and "Proofreading" in html,
        "has_formatting_card": "Book Formatting" in html,
        "has_marketing_card": "Book Marketing" in html,
        "has_publish_cta": "Publish My Book" in html,
        "has_explore_cta": "Explore Services" in html,
        "has_style_block": "<style>" in html and "--eb-navy: #1a2a44" in html,
        "has_navy": "#1a2a44" in html,
        "has_cream": "#f8f4e9" in html,
        "has_gold": "#c9a961" in html,
        "footer_privacy": "/privacy-policy/" in html,
        "footer_terms": "/terms-of-service/" in html,
        "copyright": "© 2026 EngenderBooks. All rights reserved." in html,
        "adsbygoogle_js_count": len(ads),
        "raw_markdown": bool(re.search(r"\*\*[A-Za-z]", body)),
        "h2_sample": [h for h in h2s if h][:12],
    }


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "site": site_base(), "actions": [], "errors": [], "warnings": []}
    try:
        content = CONTENT.read_text(encoding="utf-8")
        if "Bring Your Book to Life" not in content:
            raise WPAgentError("home-modern.html is missing the approved hero headline.")

        snapshot = snapshot_homepage()
        report["actions"].append(snapshot)

        update = update_page(PAGE_ID, content=content, dry_run=False)
        report["actions"].append(
            {
                "target": "homepage_id_8",
                "ok": update.get("ok"),
                "page_id": PAGE_ID,
                "url": LIVE_URL,
                "history_file": update.get("history_file"),
                "operation": "updated",
            }
        )

        time.sleep(2)
        live = verify_live()
        report["live_verification"] = live
        write_deploy_note(snapshot, update, live)

        missing = [key for key, val in live.items() if key.startswith("has_") and val is False]
        if missing:
            report["warnings"].append({"missing_live_markers": missing})
        if live.get("adsbygoogle_js_count", 0) > 1:
            report["warnings"].append({"adsense_script_count": live["adsbygoogle_js_count"]})
        if not live.get("has_style_block"):
            report["warnings"].append("Inline <style> block was not present in the public HTML. Check kses filtering.")

        report["rollback"] = {
            "history_file": snapshot.get("history_file"),
            "restore_command": snapshot.get("restore_command"),
            "reference_file": str(DEPLOY_NOTE.relative_to(ROOT)),
        }
        report["ok"] = (
            snapshot.get("ok")
            and update.get("ok")
            and live.get("http_status") == 200
            and live.get("has_headline")
            and live.get("has_featured_books")
            and live.get("has_publishing_services")
        )
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc)})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
