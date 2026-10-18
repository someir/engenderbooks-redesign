#!/usr/bin/env python3
"""Rebuild the header wp_navigation post with a nested page hierarchy."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wp_agent import (  # noqa: E402
    ROOT,
    WPAgentError,
    emit,
    history_path,
    load_env_file,
    request,
    rest_root,
    site_base,
    write_history,
)

NAV_ID = 294
NOTE = ROOT / "audit" / "menu-hierarchy.md"

# Verified live pages (do not create new ones).
PAGES = {
    "home": {"id": 8, "label": "Home", "url": "https://engenderbooks.com/"},
    "about": {"id": 941, "label": "About Us", "url": "https://engenderbooks.com/about-us/"},
    "author": {
        "id": 99,
        "label": "About the Author",
        "url": "https://engenderbooks.com/contact/about-the-author/",
    },
    "hfr": {"id": 80, "label": "HIRED FOR RESULTS", "url": "https://engenderbooks.com/hired-for-results/"},
    "toc": {
        "id": 255,
        "label": "Table of Contents",
        "url": "https://engenderbooks.com/hired-for-results/full_toc_page/",
    },
    "resources": {
        "id": 110,
        "label": "Project Resources & Templates",
        "url": "https://engenderbooks.com/hired-for-results/resources/",
    },
    "free_chapter": {
        "id": 85,
        "label": "Free Chapter Download",
        "url": "https://engenderbooks.com/hired-for-results/free-chapter-download/",
    },
    "self_assessment": {
        "id": 112,
        "label": "Project Management Self-Assessments",
        "url": "https://engenderbooks.com/hired-for-results/self-assessment/",
    },
    "quiz7": {
        "id": 123,
        "label": "Quiz for Ch.7 Risk and Quality Management in Engineering Projects",
        "url": "https://engenderbooks.com/hired-for-results/self-assessment/quiz-risk/",
    },
    "quiz8": {
        "id": 125,
        "label": "Quiz for Ch.8 Communication & Stakeholder Engagement in Engineering",
        "url": "https://engenderbooks.com/hired-for-results/self-assessment/self-assessment-ch-8/",
    },
    "quiz10": {
        "id": 127,
        "label": "Quiz for Ch. 10 Technical Project Leadership and Team Management",
        "url": "https://engenderbooks.com/hired-for-results/self-assessment/quiz-leadership/",
    },
    "cpm": {
        "id": 773,
        "label": "Construction CPM Scheduling",
        "url": "https://engenderbooks.com/construction-cpm-scheduling-book/",
    },
    "blog": {"id": 102, "label": "Blog", "url": "https://engenderbooks.com/blog/"},
    "contact": {"id": 12, "label": "Contact", "url": "https://engenderbooks.com/contact/"},
}

BOOKS_WRAPPER = {
    "label": "Books & Services",
    "url": "https://engenderbooks.com/#eb-featured",
}


def _attrs(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def link(item: dict) -> str:
    return (
        f'<!-- wp:navigation-link {_attrs({"label": item["label"], "type": "page", "id": item["id"], "url": item["url"], "kind": "post-type"})} /-->'
    )


def submenu_open(item: dict, *, custom: bool = False) -> str:
    if custom:
        payload = {"label": item["label"], "url": item["url"], "kind": "custom"}
    else:
        payload = {
            "label": item["label"],
            "type": "page",
            "id": item["id"],
            "url": item["url"],
            "kind": "post-type",
        }
    return f"<!-- wp:navigation-submenu {_attrs(payload)} -->"


def submenu_close() -> str:
    return "<!-- /wp:navigation-submenu -->"


def build_navigation() -> str:
    p = PAGES
    blocks = [
        link(p["home"]),
        submenu_open(p["about"]),
        link(p["author"]),
        submenu_close(),
        submenu_open(BOOKS_WRAPPER, custom=True),
        submenu_open(p["hfr"]),
        link(p["toc"]),
        link(p["resources"]),
        link(p["free_chapter"]),
        submenu_open(p["self_assessment"]),
        link(p["quiz7"]),
        link(p["quiz8"]),
        link(p["quiz10"]),
        submenu_close(),
        submenu_close(),
        link(p["cpm"]),
        submenu_close(),
        link(p["blog"]),
        link(p["contact"]),
    ]
    return "\n\n".join(blocks) + "\n"


def fetch_navigation(nav_id: int) -> dict:
    nav = request("GET", f"{rest_root()}/navigation/{nav_id}", query={"context": "edit"})
    if not isinstance(nav, dict):
        raise WPAgentError(f"Unexpected navigation response for {nav_id}")
    return nav


def snapshot_navigation(nav: dict) -> Path:
    path = history_path(NAV_ID, "nav-hierarchy-preupdate")
    write_history(
        path,
        {
            "action": "navigation_hierarchy_preupdate",
            "nav_id": NAV_ID,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "before": {
                "id": nav.get("id"),
                "slug": nav.get("slug"),
                "status": nav.get("status"),
                "title": nav.get("title"),
                "content": nav.get("content"),
            },
            "restore": (
                f"PUT {rest_root()}/navigation/{NAV_ID} with content from this snapshot"
            ),
        },
    )
    return path


def update_navigation(content: str) -> dict:
    return request("POST", f"{rest_root()}/navigation/{NAV_ID}", body={"content": content})


def flush_cache() -> dict:
    try:
        return {"ok": True, "result": request("POST", f"{site_base()}/wp-json/wp-super-cache/v1/cache", body={})}
    except WPAgentError as exc:
        return {"ok": False, "status": exc.status, "error": str(exc)}


def http_get(url: str) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": "EngenderBooksWPAgent/1.0", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=30) as response:
        return response.status, response.read().decode("utf-8", "replace")


def verify_structure(raw: str) -> dict:
    needed = [
        '"label":"Home"',
        '"label":"About Us"',
        '"label":"About the Author"',
        '"label":"Books & Services"',
        '"label":"HIRED FOR RESULTS"',
        '"label":"Table of Contents"',
        '"label":"Project Resources & Templates"',
        '"label":"Free Chapter Download"',
        '"label":"Project Management Self-Assessments"',
        "quiz-risk",
        "self-assessment-ch-8",
        "quiz-leadership",
        '"label":"Construction CPM Scheduling"',
        '"label":"Blog"',
        '"label":"Contact"',
        "wp:navigation-submenu",
        "wp:navigation-link",
    ]
    # JSON in stored content may escape & as \u0026
    hay = raw.replace("\\u0026", "&")
    missing = [item for item in needed if item not in hay]
    opens = hay.count("<!-- wp:navigation-submenu")
    closes = hay.count("<!-- /wp:navigation-submenu -->")
    return {
        "missing": missing,
        "submenu_open": opens,
        "submenu_close": closes,
        "balanced": opens == closes and opens >= 4,
        "has_books_wrapper": "Books & Services" in hay,
        "quiz8_url_ok": "self-assessment-ch-8" in hay,
        "author_existing_url": "/contact/about-the-author/" in hay,
        "toc_existing_url": "full_toc_page" in hay,
    }


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "actions": [], "errors": []}
    try:
        before = fetch_navigation(NAV_ID)
        snap = snapshot_navigation(before)
        report["actions"].append(
            {
                "target": "snapshot",
                "nav_id": NAV_ID,
                "history_file": str(snap.relative_to(ROOT)),
                "old_len": len(((before.get("content") or {}).get("raw") or "")),
            }
        )
        content = build_navigation()
        updated = update_navigation(content)
        raw = ((updated.get("content") or {}).get("raw") or content)
        structure = verify_structure(raw)
        cache = flush_cache()
        header_status, header_html = http_get("https://engenderbooks.com/")
        report["actions"].append({"target": "update_nav_294", "ok": updated.get("id") == NAV_ID})
        report["actions"].append({"target": "flush_super_cache", **cache})
        report["structure"] = structure
        report["nav_id"] = NAV_ID
        report["header_ref"] = "twentytwentyfive//header → navigation ref 294"
        report["live_home_http"] = header_status
        report["menu_tree"] = [
            "Home (/)",
            "About Us (/about-us/)",
            "  About the Author (/contact/about-the-author/) [existing URL]",
            "Books & Services (#eb-featured wrapper, no new page)",
            "  HIRED FOR RESULTS (/hired-for-results/)",
            "    Table of Contents (/hired-for-results/full_toc_page/)",
            "    Project Resources & Templates (/hired-for-results/resources/)",
            "    Free Chapter Download (/hired-for-results/free-chapter-download/)",
            "    Project Management Self-Assessments (/hired-for-results/self-assessment/)",
            "      Quiz Ch.7 (/hired-for-results/self-assessment/quiz-risk/)",
            "      Quiz Ch.8 (/hired-for-results/self-assessment/self-assessment-ch-8/)",
            "      Quiz Ch.10 (/hired-for-results/self-assessment/quiz-leadership/)",
            "  Construction CPM Scheduling (/construction-cpm-scheduling-book/)",
            "Blog (/blog/)",
            "Contact (/contact/)",
        ]
        NOTE.write_text(
            "\n".join(
                [
                    "# Header navigation hierarchy",
                    "",
                    f"- Applied: {datetime.now(timezone.utc).isoformat()}",
                    f"- Active header nav: wp_navigation `{NAV_ID}` (`ref` in twentytwentyfive//header)",
                    f"- Rollback: `{snap.relative_to(ROOT)}`",
                    f"- Super Cache flush: {cache}",
                    "",
                    "```",
                    *report["menu_tree"],
                    "```",
                    "",
                    "Books & Services is a custom submenu wrapper (no new page).",
                    "About the Author and TOC use existing permalinks, not new slugs.",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        report["ok"] = (
            updated.get("id") == NAV_ID
            and not structure["missing"]
            and structure["balanced"]
            and header_status == 200
        )
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc)})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
