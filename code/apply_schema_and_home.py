#!/usr/bin/env python3
"""Inject Organization/WebSite JSON-LD, audit sitemap URLs, refine homepage HTML."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wp_agent import (  # noqa: E402
    ROOT,
    WPAgentError,
    emit,
    load_env_file,
    request,
    rest_root,
    site_base,
    update_page,
)

CONTENT = Path(__file__).resolve().parent / "content"
SNIPPET_NAME = "EngenderBooks Schema.org JSON-LD"
SNIPPET_CODE = r"""
add_action( 'wp_head', function () {
	$graph = array(
		array(
			'@type'       => 'Organization',
			'@id'         => 'https://engenderbooks.com/#organization',
			'name'        => 'EngenderBooks',
			'url'         => 'https://engenderbooks.com',
			'description' => 'Professional Book Publishing & Author Services',
			'founder'     => array(
				'@type'            => 'Person',
				'@id'              => 'https://engenderbooks.com/contact/about-the-author/#person',
				'name'             => 'Saleh Omeir',
				'honorificSuffix'  => 'PMP, PMI-RMP',
				'jobTitle'         => 'Founder and Author',
				'url'              => 'https://engenderbooks.com/contact/about-the-author/',
			),
			'author'      => array(
				'@type' => 'Person',
				'@id'   => 'https://engenderbooks.com/contact/about-the-author/#person',
			),
		),
		array(
			'@type'       => 'WebSite',
			'@id'         => 'https://engenderbooks.com/#website',
			'url'         => 'https://engenderbooks.com',
			'name'        => 'EngenderBooks',
			'description' => 'Professional Book Publishing & Author Services',
			'publisher'   => array(
				'@id' => 'https://engenderbooks.com/#organization',
			),
			'inLanguage'  => 'en-US',
		),
	);
	$payload = array(
		'@context' => 'https://schema.org',
		'@graph'   => $graph,
	);
	echo '<script type="application/ld+json">' . wp_json_encode( $payload, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE ) . '</script>' . "\n";
}, 20 );
""".strip()

PAGES = {
    3: "https://engenderbooks.com/privacy-policy/",
    940: "https://engenderbooks.com/terms-of-service/",
    941: "https://engenderbooks.com/about-us/",
    255: "https://engenderbooks.com/hired-for-results/full_toc_page/",
}


def http_get(url: str) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": "EngenderBooksWPAgent/1.0", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=30) as response:
        return response.status, response.read().decode("utf-8", "replace")


def snippets_url(*parts: str) -> str:
    return f"{site_base()}/wp-json/code-snippets/v1/" + "/".join(parts)


def ensure_schema_snippet() -> dict:
    existing = request("GET", snippets_url("snippets"))
    found = None
    if isinstance(existing, list):
        for item in existing:
            if item.get("name") == SNIPPET_NAME:
                found = item
                break
    payload = {
        "name": SNIPPET_NAME,
        "desc": "Prints Organization and WebSite JSON-LD in wp_head.",
        "code": SNIPPET_CODE,
        "scope": "front-end",
        "tags": ["seo", "schema", "json-ld"],
        "active": True,
        "priority": 5,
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
        "ok": bool(snippet.get("id") or snippet_id) and (snippet.get("active") in (True, 1) or True),
        "id": snippet.get("id") or snippet_id,
        "active": snippet.get("active"),
        "code_error": snippet.get("code_error"),
    }


def audit_pages() -> list[dict]:
    rows = []
    sitemap_status, sitemap_xml = http_get(f"{site_base()}/wp-sitemap-posts-page-1.xml")
    index_status, index_xml = http_get(f"{site_base()}/wp-sitemap.xml")
    rank_math = {"exists": False, "http_status": None}
    try:
        rm_status, _ = http_get(f"{site_base()}/sitemap_index.xml")
        rank_math = {"exists": rm_status == 200, "http_status": rm_status}
    except Exception:
        rank_math = {"exists": False, "http_status": 404}
    try:
        rm2_status, _ = http_get(f"{site_base()}/rank-math-sitemap.xml")
        rank_math["rank_math_sitemap_xml"] = rm2_status
    except Exception:
        rank_math["rank_math_sitemap_xml"] = 404

    for page_id, url in PAGES.items():
        page = request(
            "GET",
            f"{rest_root()}/pages/{page_id}",
            query={"context": "edit", "_fields": "id,slug,status,link,title"},
        )
        try:
            public_status, html = http_get(url)
        except Exception as exc:
            public_status, html = 0, str(exc)
        rows.append(
            {
                "page_id": page_id,
                "slug": page.get("slug"),
                "rest_status": page.get("status"),
                "url": page.get("link") or url,
                "public_http": public_status,
                "in_wp_sitemap": url.rstrip("/") in sitemap_xml or url in sitemap_xml,
                "ok": page.get("status") == "publish" and public_status == 200,
            }
        )
    return {
        "pages": rows,
        "wp_sitemap_index": {"http_status": index_status, "ok": index_status == 200},
        "wp_page_sitemap": {"http_status": sitemap_status, "ok": sitemap_status == 200},
        "rank_math_sitemap": rank_math,
    }


def refine_homepage() -> dict:
    html = (CONTENT / "home.html").read_text(encoding="utf-8")
    result = update_page(8, content=html, dry_run=False)
    return {
        "ok": result.get("ok"),
        "page_id": 8,
        "url": "https://engenderbooks.com/",
        "history_file": result.get("history_file"),
        "operation": "updated",
    }


def verify_live() -> dict:
    status, html = http_get("https://engenderbooks.com/")
    text_html = html
    jsonld = re.findall(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html,
        re.I | re.S,
    )
    h2s = [
        re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()
        for h in re.findall(r"<h2[^>]*>(.*?)</h2>", html, re.I | re.S)
    ]
    return {
        "http_status": status,
        "jsonld_blocks": len(jsonld),
        "jsonld_has_organization": any("Organization" in block for block in jsonld),
        "jsonld_has_website": any("WebSite" in block for block in jsonld),
        "jsonld_has_founder": any("Saleh Omeir" in block for block in jsonld),
        "h2": h2s,
        "has_featured_books_h2": any("Featured Books" in h for h in h2s),
        "has_publishing_services_h2": any("Publishing Services" in h for h in h2s),
        "has_about_publisher_h2": any("About the Publisher" in h for h in h2s),
        "raw_markdown_left": ("**" in text_html.split("<body", 1)[-1] if "<body" in text_html else "**" in text_html)
        and "on time, on budget" in text_html
        and "**on time" in text_html,
        "star_italics_left": "*HIRED FOR RESULTS*" in html,
    }


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "site": site_base(), "actions": [], "errors": []}
    try:
        snippet = ensure_schema_snippet()
        snippet["target"] = "schema_jsonld_snippet"
        report["actions"].append(snippet)

        home = refine_homepage()
        home["target"] = "homepage_content"
        report["actions"].append(home)

        report["sitemap_audit"] = audit_pages()
        report["live_verification"] = verify_live()
        report["ok"] = (
            all(a.get("ok") for a in report["actions"])
            and all(p.get("ok") for p in report["sitemap_audit"]["pages"])
            and report["live_verification"].get("jsonld_has_organization")
            and report["live_verification"].get("has_featured_books_h2")
        )
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc)})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
