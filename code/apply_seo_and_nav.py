#!/usr/bin/env python3
"""Set Rank Math meta via REST and clean the primary navigation."""

from __future__ import annotations

import json
import re
import sys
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
    rest_root,
    site_base,
    snapshot_page,
    update_page,
    write_history,
)

SNIPPET_NAME = "EngenderBooks Rank Math REST meta"
SNIPPET_CODE = r"""
add_action( 'init', function () {
	$keys = array(
		'rank_math_title',
		'rank_math_description',
		'rank_math_focus_keyword',
	);
	foreach ( array( 'page', 'post' ) as $type ) {
		foreach ( $keys as $key ) {
			register_post_meta(
				$type,
				$key,
				array(
					'show_in_rest'      => true,
					'single'            => true,
					'type'              => 'string',
					'auth_callback'     => function () {
						return current_user_can( 'edit_pages' ) || current_user_can( 'edit_posts' );
					},
					'sanitize_callback' => 'sanitize_text_field',
				)
			);
		}
	}
} );

add_filter( 'document_title_parts', function ( $parts ) {
	$post_id = get_queried_object_id();
	if ( ! $post_id ) {
		return $parts;
	}
	$title = get_post_meta( $post_id, 'rank_math_title', true );
	if ( $title ) {
		$parts['title'] = $title;
		unset( $parts['tagline'] );
		if ( is_front_page() ) {
			unset( $parts['site'] );
		}
	}
	return $parts;
}, 99 );

add_action( 'wp_head', function () {
	$post_id = get_queried_object_id();
	if ( ! $post_id ) {
		return;
	}
	$title = get_post_meta( $post_id, 'rank_math_title', true );
	$desc  = get_post_meta( $post_id, 'rank_math_description', true );
	$kw    = get_post_meta( $post_id, 'rank_math_focus_keyword', true );
	if ( $desc ) {
		printf( "<meta name=\"description\" content=\"%s\" />\n", esc_attr( $desc ) );
		printf( "<meta property=\"og:description\" content=\"%s\" />\n", esc_attr( $desc ) );
	}
	if ( $title ) {
		printf( "<meta property=\"og:title\" content=\"%s\" />\n", esc_attr( $title ) );
	}
	if ( $kw ) {
		printf( "<meta name=\"keywords\" content=\"%s\" />\n", esc_attr( $kw ) );
	}
}, 5 );
""".strip()

HOME_TITLE = "EngenderBooks | Professional Book Publishing & Author Services"
HOME_DESC = (
    "Empowering authors to bring their stories to life. Professional book publishing, "
    "editing, formatting, and marketing services by EngenderBooks."
)
HOME_KW = "book publishing services"
ABOUT_DESC = (
    "Learn about EngenderBooks, our publishing philosophy, editorial standards, "
    "and mission to empower independent authors."
)
PRIVACY_DESC = (
    "How EngenderBooks collects and uses information, including cookies, Google AdSense "
    "advertising, analytics, and your choices for opting out of personalized ads."
)
TERMS_DESC = (
    "Terms of use for engenderbooks.com, covering intellectual property, acceptable use, "
    "advertising, disclaimers, liability, and how to contact EngenderBooks."
)

NAV_294 = """<!-- wp:site-logo /-->

<!-- wp:navigation-link {"label":"Home","type":"page","id":8,"url":"https://engenderbooks.com/","kind":"post-type"} /-->

<!-- wp:navigation-submenu {"label":"About Us","type":"page","id":941,"url":"https://engenderbooks.com/about-us/","kind":"post-type"} -->
<!-- wp:navigation-link {"label":"About the Author","type":"page","id":99,"url":"https://engenderbooks.com/contact/about-the-author/","kind":"post-type"} /-->
<!-- /wp:navigation-submenu -->

<!-- wp:navigation-submenu {"label":"Books & Services","type":"page","id":80,"url":"https://engenderbooks.com/hired-for-results/","kind":"post-type"} -->
<!-- wp:navigation-link {"label":"HIRED FOR RESULTS","type":"page","id":80,"url":"https://engenderbooks.com/hired-for-results/","kind":"post-type"} /-->
<!-- wp:navigation-link {"label":"Table of Contents","type":"page","id":255,"url":"https://engenderbooks.com/hired-for-results/full_toc_page/","kind":"post-type"} /-->
<!-- wp:navigation-link {"label":"Construction CPM Scheduling","type":"page","id":773,"url":"https://engenderbooks.com/construction-cpm-scheduling-book/","kind":"post-type"} /-->
<!-- wp:navigation-link {"label":"Project Resources & Templates","type":"page","id":110,"url":"https://engenderbooks.com/hired-for-results/resources/","kind":"post-type"} /-->
<!-- wp:navigation-link {"label":"Free Chapter Download","type":"page","id":85,"url":"https://engenderbooks.com/hired-for-results/free-chapter-download/","kind":"post-type"} /-->
<!-- /wp:navigation-submenu -->

<!-- wp:navigation-link {"label":"Blog","type":"page","id":102,"url":"https://engenderbooks.com/blog/","kind":"post-type"} /-->

<!-- wp:navigation-link {"label":"Contact","type":"page","id":12,"url":"https://engenderbooks.com/contact/","kind":"post-type"} /-->
"""


def snippets_url(*parts: str) -> str:
    path = "/".join(parts)
    return f"{site_base()}/wp-json/code-snippets/v1/{path}" if path else f"{site_base()}/wp-json/code-snippets/v1"


def ensure_rank_math_plugin() -> dict:
    plugin = request("GET", f"{rest_root()}/plugins/seo-by-rank-math/rank-math")
    if plugin.get("status") != "active":
        plugin = request("POST", f"{rest_root()}/plugins/seo-by-rank-math/rank-math", body={"status": "active"})
    return {"plugin": plugin.get("plugin"), "status": plugin.get("status"), "version": plugin.get("version")}


def ensure_snippet() -> dict:
    existing = request("GET", snippets_url("snippets"))
    found = None
    if isinstance(existing, list):
        for item in existing:
            if item.get("name") == SNIPPET_NAME:
                found = item
                break
    payload = {
        "name": SNIPPET_NAME,
        "desc": "Registers rank_math_* post meta for REST writes and prints description/OG tags.",
        "code": SNIPPET_CODE,
        "scope": "global",
        "tags": ["seo", "rank-math", "rest"],
        "active": True,
        "priority": 1,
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
        "operation": operation,
        "ok": bool(snippet.get("active") or snippet.get("id")),
        "id": snippet.get("id") or snippet_id,
        "active": snippet.get("active"),
        "code_error": snippet.get("code_error"),
    }


def set_rank_math_meta(page_id: int, meta: dict[str, str]) -> dict:
    before = fetch_page(page_id)
    log = {
        "action": "update_rank_math_meta",
        "page_id": page_id,
        "site": site_base(),
        "timestamp": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "before": snapshot_page(before),
        "requested": {"meta": meta},
        "after": None,
        "status": "pending",
        "error": None,
    }
    log_path = history_path(page_id, "rank-math-meta")
    write_history(log_path, log)
    after = request("POST", f"{rest_root()}/pages/{page_id}", body={"meta": meta})
    stored = (after.get("meta") or {}) if isinstance(after, dict) else {}
    log["after"] = snapshot_page(after) if isinstance(after, dict) else after
    log["stored_meta"] = {k: stored.get(k) for k in meta}
    log["status"] = "updated"
    log["ok"] = all(stored.get(k) == v for k, v in meta.items())
    log["history_file"] = str(log_path.relative_to(ROOT))
    write_history(log_path, log)
    return {
        "ok": log["ok"],
        "page_id": page_id,
        "url": after.get("link") if isinstance(after, dict) else None,
        "title": (after.get("title") or {}).get("raw") if isinstance(after, dict) else None,
        "requested_meta": meta,
        "stored_meta": log["stored_meta"],
        "history_file": log["history_file"],
        "http_status": 200,
    }


def update_navigation(nav_id: int, content: str) -> dict:
    before = request("GET", f"{rest_root()}/navigation/{nav_id}", query={"context": "edit"})
    log_path = history_path(nav_id, "navigation")
    write_history(
        log_path,
        {
            "action": "update_navigation",
            "page_id": nav_id,
            "before": {
                "title": before.get("title"),
                "content": (before.get("content") or {}).get("raw"),
            },
            "requested_content": content,
        },
    )
    after = request("POST", f"{rest_root()}/navigation/{nav_id}", body={"content": content})
    raw = ((after.get("content") or {}).get("raw") if isinstance(after, dict) else "") or ""
    return {
        "ok": True,
        "navigation_id": nav_id,
        "slug": after.get("slug") if isinstance(after, dict) else None,
        "has_full_toc": "FULL_TOC_PAGE" in raw,
        "has_hfr_home": "Home – HFR" in raw or "Home \\u2013 HFR" in raw,
        "history_file": str(log_path.relative_to(ROOT)),
        "http_status": 200,
    }


def relabel_navigation(nav_id: int) -> dict:
    before = request("GET", f"{rest_root()}/navigation/{nav_id}", query={"context": "edit"})
    raw = ((before.get("content") or {}).get("raw") or "")
    updated = raw.replace('"label":"FULL_TOC_PAGE"', '"label":"Table of Contents"')
    updated = updated.replace('"label":"Home – HFR"', '"label":"Home"')
    if updated == raw:
        return {
            "ok": True,
            "navigation_id": nav_id,
            "slug": before.get("slug"),
            "changed": False,
            "has_full_toc": "FULL_TOC_PAGE" in raw,
            "has_hfr_home": "Home – HFR" in raw,
            "http_status": 200,
        }
    return update_navigation(nav_id, updated)


def live_head(url: str) -> dict:
    req = Request(url, headers={"User-Agent": "EngenderBooksWPAgent/1.0", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=30) as response:
        html = response.read().decode("utf-8", "replace")
        status = response.status
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    desc = re.search(
        r'<meta[^>]+name=["\']description["\'][^>]*content=["\']([^"\']*)["\']',
        html,
        re.I,
    ) or re.search(
        r'<meta[^>]+content=["\']([^"\']*)["\'][^>]*name=["\']description["\']',
        html,
        re.I,
    )
    labels = re.findall(r'wp-block-navigation-item__label">(.*?)<', html)
    return {
        "http_status": status,
        "title": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", title.group(1))).strip() if title else None,
        "meta_description": desc.group(1) if desc else None,
        "nav_has_full_toc": "FULL_TOC_PAGE" in html,
        "nav_has_hfr_home": "Home – HFR" in html,
        "nav_has_about": any("About Us" in x for x in labels) or "About Us" in html,
        "nav_has_home": '"label":"Home"' in html or ">Home<" in html,
        "nav_labels_sample": labels[:12],
    }


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "site": site_base(), "actions": [], "errors": []}
    try:
        report["actions"].append({"target": "rank_math_plugin", **ensure_rank_math_plugin(), "ok": True})
        snippet = ensure_snippet()
        report["actions"].append({"target": "code_snippet_rank_math_rest", **snippet})

        metas = [
            (8, {"rank_math_title": HOME_TITLE, "rank_math_description": HOME_DESC, "rank_math_focus_keyword": HOME_KW}, "homepage"),
            (941, {"rank_math_description": ABOUT_DESC}, "about_us"),
            (3, {"rank_math_description": PRIVACY_DESC}, "privacy_policy"),
            (940, {"rank_math_description": TERMS_DESC}, "terms_of_service"),
        ]
        for page_id, meta, target in metas:
            result = set_rank_math_meta(page_id, meta)
            result["target"] = target
            result["operation"] = "updated_meta"
            report["actions"].append(result)

        toc = update_page(255, title="Table of Contents", dry_run=False)
        report["actions"].append(
            {
                "target": "table_of_contents_page",
                "operation": "updated",
                "ok": toc.get("ok"),
                "page_id": 255,
                "url": (toc.get("after") or {}).get("link"),
                "title": "Table of Contents",
                "history_file": toc.get("history_file"),
                "http_status": 200,
            }
        )

        nav_primary = update_navigation(294, NAV_294)
        nav_primary["target"] = "navigation_menu_294"
        nav_primary["operation"] = "updated"
        report["actions"].append(nav_primary)

        nav_alt = relabel_navigation(4)
        nav_alt["target"] = "navigation_4"
        nav_alt["operation"] = "updated" if nav_alt.get("changed", True) else "unchanged"
        report["actions"].append(nav_alt)

        report["verification"] = {
            "home": live_head("https://engenderbooks.com/"),
            "about": live_head("https://engenderbooks.com/about-us/"),
            "privacy": live_head("https://engenderbooks.com/privacy-policy/"),
            "terms": live_head("https://engenderbooks.com/terms-of-service/"),
        }
        report["ok"] = all(a.get("ok") for a in report["actions"] if "ok" in a)
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc), "payload": exc.payload})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
