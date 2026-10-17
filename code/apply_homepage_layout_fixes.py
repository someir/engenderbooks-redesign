#!/usr/bin/env python3
"""Fix homepage service-card width, top AdSense gap, and sticky header."""

from __future__ import annotations

import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wp_agent import (  # noqa: E402
    ROOT,
    WPAgentError,
    emit,
    fetch_page,
    history_path,
    load_env_file,
    request,
    snapshot_page,
    site_base,
    update_page,
    write_history,
)

CONTENT = Path(__file__).resolve().parent / "content" / "home-modern.html"
NOTE = ROOT / "audit" / "homepage-layout-fixes.md"
PAGE_ID = 8
LIVE_URL = "https://engenderbooks.com/"
SNIPPET_NAME = "EngenderBooks homepage chrome (sticky header + top ad gap)"
SNIPPET_CODE = r"""
add_action( 'wp_head', function () {
	echo '<style id="eb-homepage-chrome">
header.wp-block-template-part {
	position: sticky;
	top: 0;
	z-index: 1000;
}
.admin-bar header.wp-block-template-part { top: 32px; }
@media screen and (max-width: 782px) {
	.admin-bar header.wp-block-template-part { top: 46px; }
}
html { scroll-padding-top: 7rem; }
body.home > ins.adsbygoogle,
body.page-id-8 > ins.adsbygoogle {
	display: none !important;
	height: 0 !important;
	max-height: 0 !important;
	min-height: 0 !important;
	margin: 0 !important;
	padding: 0 !important;
	overflow: hidden !important;
	visibility: hidden !important;
}
body.home .hero-section,
body.page-id-8 .hero-section {
	min-height: 0 !important;
}
</style>' . "\n";
}, 99 );
""".strip()


def snippets_url(*parts: str) -> str:
    return f"{site_base()}/wp-json/code-snippets/v1/" + "/".join(parts)


def http_get(url: str) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": "EngenderBooksWPAgent/1.0", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=30) as response:
        return response.status, response.read().decode("utf-8", "replace")


def snapshot_homepage() -> dict:
    before = fetch_page(PAGE_ID)
    path = history_path(PAGE_ID, "layout-fixes-predeploy")
    payload = {
        "action": "homepage_layout_fixes_predeploy_snapshot",
        "page_id": PAGE_ID,
        "site": site_base(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "before": snapshot_page(before),
        "restore": f"python3 code/wp_agent.py restore --log {path.relative_to(ROOT)} --yes",
    }
    write_history(path, payload)
    return {
        "target": "predeploy_snapshot",
        "ok": True,
        "page_id": PAGE_ID,
        "content_chars": len(((before.get("content") or {}).get("raw") or "")),
        "history_file": str(path.relative_to(ROOT)),
        "restore_command": payload["restore"],
    }


def ensure_chrome_snippet() -> dict:
    existing = request("GET", snippets_url("snippets"))
    found = None
    if isinstance(existing, list):
        for item in existing:
            if item.get("name") == SNIPPET_NAME:
                found = item
                break
    payload = {
        "name": SNIPPET_NAME,
        "desc": "Sticky site header, collapse homepage body-level AdSense slot, neutralize leftover 70vh hero CSS.",
        "code": SNIPPET_CODE,
        "scope": "front-end",
        "tags": ["homepage", "header", "adsense"],
        "active": True,
        "priority": 2,
    }
    if found:
        snippet = request("PUT", snippets_url("snippets", str(found["id"])), body=payload)
        operation = "updated"
    else:
        snippet = request("POST", snippets_url("snippets"), body=payload)
        operation = "created"
    snippet_id = snippet.get("id") or (found or {}).get("id")
    if snippet_id and not snippet.get("active"):
        snippet = request("POST", snippets_url("snippets", str(snippet_id), "activate"), body={})
    return {
        "target": "homepage_chrome_snippet",
        "operation": operation,
        "ok": bool(snippet_id),
        "id": snippet.get("id") or snippet_id,
        "active": snippet.get("active"),
        "code_error": snippet.get("code_error"),
    }


def verify() -> dict:
    status, html = http_get(f"{LIVE_URL}?eb_layout={int(time.time())}")
    return {
        "http_status": status,
        "has_services_grid": "eb-services-grid" in html,
        "has_service_breakpoints": "min-width: 1025px" in html and "eb-services-grid" in html,
        "has_editing": "Editing" in html and "Proofreading" in html,
        "has_formatting": "Book Formatting" in html,
        "has_marketing": "Book Marketing" in html,
        "has_sticky_css": "position: sticky" in html and "header.wp-block-template-part" in html,
        "has_top_ad_collapse": "body.home > ins.adsbygoogle" in html,
        "has_headline": "Bring Your Book to Life" in html,
        "gutenberg_service_columns": 'id="eb-services"' in html and "wp-block-columns" in html.split('id="eb-services"', 1)[-1][:2500],
    }


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "site": site_base(), "actions": [], "errors": [], "warnings": []}
    try:
        snap = snapshot_homepage()
        report["actions"].append(snap)

        content = CONTENT.read_text(encoding="utf-8")
        update = update_page(PAGE_ID, content=content, dry_run=False)
        report["actions"].append(
            {
                "target": "homepage_id_8",
                "ok": update.get("ok"),
                "history_file": update.get("history_file"),
                "operation": "updated",
            }
        )

        snippet = ensure_chrome_snippet()
        report["actions"].append(snippet)

        time.sleep(2)
        live = verify()
        report["live_verification"] = live
        NOTE.write_text(
            "\n".join(
                [
                    "# Homepage layout fixes",
                    "",
                    f"- Deployed: {datetime.now(timezone.utc).isoformat()}",
                    f"- Rollback snapshot: `{snap.get('history_file')}`",
                    f"- Restore: `{snap.get('restore_command')}`",
                    f"- Chrome snippet: {snippet.get('id')} ({snippet.get('operation')})",
                    f"- Live HTTP: {live.get('http_status')}",
                    "",
                    "Diagnosis: body-level AdSense `<ins>` was injected above the skip link/header;",
                    "service cards used constrained Gutenberg columns; header was not sticky.",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        report["rollback"] = {
            "history_file": snap.get("history_file"),
            "restore_command": snap.get("restore_command"),
            "reference_file": str(NOTE.relative_to(ROOT)),
        }
        if live.get("gutenberg_service_columns"):
            report["warnings"].append("Publishing Services still contains wp-block-columns markup.")
        report["ok"] = (
            snap.get("ok")
            and update.get("ok")
            and snippet.get("ok")
            and live.get("http_status") == 200
            and live.get("has_services_grid")
            and live.get("has_sticky_css")
            and live.get("has_top_ad_collapse")
        )
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc)})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
