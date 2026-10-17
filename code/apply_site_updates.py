#!/usr/bin/env python3
"""Apply homepage SEO and AdSense-required pages on the live WordPress site."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wp_agent import (
    WPAgentError,
    create_page,
    emit,
    env,
    fetch_page,
    find_page_by_slug,
    load_env_file,
    rendered,
    test_connection,
    update_page,
    update_settings,
)

ROOT = Path(__file__).resolve().parent.parent
CONTENT = Path(__file__).resolve().parent / "content"

HOME_TITLE = "EngenderBooks | Professional Book Publishing & Author Services"
HOME_DESCRIPTION = (
    "Empowering authors to bring their stories to life. Professional book publishing, "
    "editing, formatting, and marketing services by EngenderBooks."
)

PRIVACY_EXCERPT = (
    "How EngenderBooks collects and uses information, including cookies, Google AdSense "
    "advertising, analytics, and your choices for opting out of personalized ads."
)
TERMS_EXCERPT = (
    "Terms that govern use of engenderbooks.com, including intellectual property, "
    "acceptable use, advertising, disclaimers, and how to contact EngenderBooks."
)
ABOUT_EXCERPT = (
    "EngenderBooks publishes practical professional books for engineers and technical "
    "leaders, with editorial standards covering accuracy, clarity, and production quality."
)


def read_html(name: str) -> str:
    path = CONTENT / name
    if not path.is_file():
        raise WPAgentError(f"Missing content file: {path}")
    return path.read_text(encoding="utf-8")


def page_text_len(page: dict) -> int:
    html = rendered(page.get("content")) or ""
    return len(html)


def upsert_page(*, slug: str, title: str, content: str, excerpt: str, existing_id: int | None = None) -> dict:
    page = None
    if existing_id:
        try:
            page = fetch_page(existing_id)
        except WPAgentError:
            page = None
    if page is None:
        page = find_page_by_slug(slug)
    if page and page.get("id"):
        result = update_page(
            int(page["id"]),
            title=title,
            content=content,
            excerpt=excerpt,
            slug=slug,
            status="publish",
            dry_run=False,
        )
        result["operation"] = "updated"
        result["slug"] = slug
        result["link"] = (result.get("after") or {}).get("link") or page.get("link")
        return result
    result = create_page(
        title=title,
        content=content,
        excerpt=excerpt,
        slug=slug,
        status="publish",
        dry_run=False,
    )
    result["operation"] = "created"
    result["slug"] = slug
    return result


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {
        "ok": False,
        "site": env("WP_SITE_URL"),
        "connection": None,
        "actions": [],
        "errors": [],
    }
    try:
        connection = test_connection()
        report["connection"] = {
            "public_ok": connection.get("public_ok"),
            "authenticated": connection.get("authenticated"),
            "user": connection.get("user"),
            "auth_error": connection.get("auth_error"),
            "auth_status": connection.get("auth_status"),
        }
        if not connection.get("authenticated"):
            report["errors"].append(
                {
                    "step": "authenticate",
                    "status": connection.get("auth_status"),
                    "error": connection.get("auth_error")
                    or "REST reachable but WordPress rejected the Application Password.",
                }
            )
            emit(report)
            return 1

        settings = update_settings(title=HOME_TITLE, description=HOME_DESCRIPTION, dry_run=False)
        report["actions"].append(
            {
                "operation": "updated",
                "target": "site_settings",
                "ok": settings.get("ok"),
                "title": (settings.get("after") or {}).get("title"),
                "description": (settings.get("after") or {}).get("description"),
                "history_file": settings.get("history_file"),
            }
        )

        home = update_page(
            8,
            title=HOME_TITLE,
            excerpt=HOME_DESCRIPTION,
            dry_run=False,
        )
        report["actions"].append(
            {
                "operation": "updated",
                "target": "homepage",
                "ok": home.get("ok"),
                "page_id": 8,
                "url": (home.get("after") or {}).get("link") or "https://engenderbooks.com/",
                "title": rendered((home.get("after") or {}).get("title_raw") or (home.get("after") or {}).get("title")),
                "history_file": home.get("history_file"),
            }
        )

        privacy = upsert_page(
            slug="privacy-policy",
            title="Privacy Policy",
            content=read_html("privacy-policy.html"),
            excerpt=PRIVACY_EXCERPT,
            existing_id=3,
        )
        report["actions"].append(
            {
                "operation": privacy.get("operation"),
                "target": "privacy_policy",
                "ok": privacy.get("ok"),
                "page_id": privacy.get("page_id") or (privacy.get("after") or {}).get("id"),
                "url": privacy.get("link") or (privacy.get("after") or {}).get("link"),
                "history_file": privacy.get("history_file"),
            }
        )

        terms = upsert_page(
            slug="terms-of-service",
            title="Terms of Service",
            content=read_html("terms-of-service.html"),
            excerpt=TERMS_EXCERPT,
        )
        report["actions"].append(
            {
                "operation": terms.get("operation"),
                "target": "terms_of_service",
                "ok": terms.get("ok"),
                "page_id": terms.get("page_id") or (terms.get("after") or {}).get("id"),
                "url": terms.get("link") or (terms.get("after") or {}).get("link"),
                "history_file": terms.get("history_file"),
            }
        )

        about_us = upsert_page(
            slug="about-us",
            title="About Us",
            content=read_html("about-us.html"),
            excerpt=ABOUT_EXCERPT,
        )
        report["actions"].append(
            {
                "operation": about_us.get("operation"),
                "target": "about_us",
                "ok": about_us.get("ok"),
                "page_id": about_us.get("page_id") or (about_us.get("after") or {}).get("id"),
                "url": about_us.get("link") or (about_us.get("after") or {}).get("link"),
                "history_file": about_us.get("history_file"),
            }
        )

        about_author = upsert_page(
            slug="about-the-author",
            title="About the Author",
            content=read_html("about-the-author.html"),
            excerpt=(
                "Saleh Omeir, PMP, PMI-RMP, is the founder of EngenderBooks and author of "
                "HIRED FOR RESULTS: Practical Project Management for Engineers."
            ),
            existing_id=99,
        )
        report["actions"].append(
            {
                "operation": about_author.get("operation"),
                "target": "about_the_author",
                "ok": about_author.get("ok"),
                "page_id": about_author.get("page_id") or (about_author.get("after") or {}).get("id"),
                "url": about_author.get("link") or (about_author.get("after") or {}).get("link"),
                "history_file": about_author.get("history_file"),
            }
        )

        report["ok"] = all(a.get("ok") for a in report["actions"]) and not report["errors"]
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"step": "execute", "status": exc.status, "error": str(exc)})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
