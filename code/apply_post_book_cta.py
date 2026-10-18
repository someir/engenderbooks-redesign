#!/usr/bin/env python3
"""Add a book CTA banner to the end of single blog posts via Code Snippets."""

from __future__ import annotations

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
    history_path,
    load_env_file,
    request,
    site_base,
    write_history,
)

SNIPPET_NAME = "EngenderBooks Single Post Book CTA"
TEST_POST = "https://engenderbooks.com/the-critical-path-your-schedules-red-line/"
NOTE = ROOT / "audit" / "post-book-cta.md"

SNIPPET_CODE = r"""
add_filter( 'the_content', function ( $content ) {
	if ( is_admin() || ! is_single() || 'post' !== get_post_type() ) {
		return $content;
	}
	if ( ! is_main_query() || ! in_the_loop() ) {
		return $content;
	}

	$chapter = esc_url( home_url( '/hired-for-results/free-chapter-download/' ) );
	$amazon  = 'https://www.amazon.com/dp/B0FXLPLJTT';

	$banner  = '<aside class="eb-post-book-cta" aria-label="HIRED FOR RESULTS">';
	$banner .= '<style>.eb-post-book-cta{background:#f8f4e9;border:2px solid #c9a961;border-radius:8px;padding:25px;margin-top:40px;color:#1a2a44}.eb-post-book-cta h2{margin:0 0 0.6rem;font-size:1.35rem;line-height:1.25;color:#1a2a44}.eb-post-book-cta p{margin:0 0 1.1rem;line-height:1.55}.eb-post-book-cta .eb-cta-row{display:flex;flex-wrap:wrap;gap:0.75rem}.eb-post-book-cta a{display:inline-flex;align-items:center;justify-content:center;min-height:2.75rem;padding:0.65rem 1.1rem;border-radius:999px;font-weight:600;text-decoration:none;line-height:1.2}.eb-post-book-cta .eb-cta-primary{background:#1a2a44;color:#fff;border:1px solid #1a2a44}.eb-post-book-cta .eb-cta-secondary{background:transparent;color:#1a2a44;border:2px solid #c9a961}</style>';
	$banner .= '<h2>Enjoyed this article? Master the skills in HIRED FOR RESULTS</h2>';
	$banner .= '<p>This article is an excerpt from HIRED FOR RESULTS: Practical Project Management for Engineers by Saleh Omeir, PMP, PMI-RMP.</p>';
	$banner .= '<div class="eb-cta-row">';
	$banner .= '<a class="eb-cta-primary" href="' . $chapter . '">Download Free Chapter 1 (PDF) →</a>';
	$banner .= '<a class="eb-cta-secondary" href="' . esc_url( $amazon ) . '" target="_blank" rel="noopener">Get the Full Book on Amazon →</a>';
	$banner .= '</div></aside>';

	return $content . $banner;
}, 20 );
""".strip()


def snippets_url(*parts: str) -> str:
    return f"{site_base()}/wp-json/code-snippets/v1/" + "/".join(parts)


def http_get(url: str) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": "EngenderBooksWPAgent/1.0", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=30) as response:
        return response.status, response.read().decode("utf-8", "replace")


def rest(method: str, url: str, body: dict | None = None):
    last: WPAgentError | None = None
    for attempt in range(4):
        try:
            return request(method, url, body=body)
        except WPAgentError as exc:
            last = exc
            time.sleep(2 ** attempt)
    raise last


def upsert_snippet() -> dict:
    existing = rest("GET", snippets_url("snippets"))
    found = None
    for item in existing or []:
        if item.get("name") == SNIPPET_NAME:
            found = item
            break
    payload = {
        "name": SNIPPET_NAME,
        "desc": "Appends a HIRED FOR RESULTS CTA banner to single blog posts only.",
        "code": SNIPPET_CODE,
        "scope": "front-end",
        "active": True,
        "priority": 10,
        "tags": ["cta", "posts"],
    }
    if found:
        path = history_path(int(found["id"]), "snippet-pre-post-book-cta")
        write_history(
            path,
            {
                "action": "snippet_pre_post_book_cta",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "before": found,
            },
        )
        snippet = rest("PUT", snippets_url("snippets", str(found["id"])), body=payload)
        op = "updated"
        snap = str(path.relative_to(ROOT))
    else:
        snippet = rest("POST", snippets_url("snippets"), body=payload)
        op = "created"
        snap = None
    sid = snippet.get("id") or (found or {}).get("id")
    if sid and not snippet.get("active"):
        snippet = rest("POST", snippets_url("snippets", str(sid), "activate"), body={})
    return {
        "ok": bool(sid) and not snippet.get("code_error") and bool(snippet.get("active")),
        "id": sid,
        "operation": op,
        "active": snippet.get("active"),
        "code_error": snippet.get("code_error"),
        "snapshot": snap,
    }


def flush_cache() -> dict:
    try:
        return {"ok": True, "result": request("POST", f"{site_base()}/wp-json/wp-super-cache/v1/cache", body={})}
    except WPAgentError as exc:
        return {"ok": False, "status": exc.status, "error": str(exc)}


def verify_post(url: str) -> dict:
    status, html = http_get(url)
    return {
        "url": url,
        "http": status,
        "has_banner": 'class="eb-post-book-cta"' in html or "eb-post-book-cta" in html,
        "has_headline": "Enjoyed this article? Master the skills in HIRED FOR RESULTS" in html,
        "has_chapter": "/hired-for-results/free-chapter-download/" in html,
        "has_amazon": "https://www.amazon.com/dp/B0FXLPLJTT" in html,
        "has_target_blank": 'rel="noopener"' in html and "B0FXLPLJTT" in html,
    }


def verify_page_not_injected() -> dict:
    status, html = http_get("https://engenderbooks.com/about-us/")
    return {
        "url": "https://engenderbooks.com/about-us/",
        "http": status,
        "banner_absent": "eb-post-book-cta" not in html,
    }


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "actions": [], "errors": []}
    try:
        snippet = upsert_snippet()
        report["actions"].append({"target": "snippet", **snippet})
        cache = flush_cache()
        report["actions"].append({"target": "flush_super_cache", **cache})
        live = verify_post(TEST_POST)
        page = verify_page_not_injected()
        report["live_post"] = live
        report["live_page_control"] = page
        NOTE.write_text(
            "\n".join(
                [
                    "# Single post book CTA",
                    "",
                    f"- Applied: {datetime.now(timezone.utc).isoformat()}",
                    f"- Snippet: {snippet.get('id')} ({snippet.get('operation')}) active={snippet.get('active')}",
                    f"- Test post: {TEST_POST} HTTP {live.get('http')} banner={live.get('has_banner')}",
                    f"- About Us control (should be absent): {page.get('banner_absent')}",
                    f"- Super Cache: {cache}",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        report["ok"] = (
            snippet.get("ok")
            and live.get("http") == 200
            and live.get("has_banner")
            and live.get("has_headline")
            and live.get("has_chapter")
            and live.get("has_amazon")
            and page.get("banner_absent")
        )
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc)})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
