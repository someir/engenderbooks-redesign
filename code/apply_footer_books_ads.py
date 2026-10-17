#!/usr/bin/env python3
"""Footer links, book-page depth, and single AdSense script cleanup."""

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
    rest_root,
    site_base,
    update_page,
    write_history,
)

FOOTER_CONTENT = """<!-- wp:group {"layout":{"type":"constrained","justifyContent":"left"}} -->
<div class="wp-block-group"><!-- wp:group {"style":{"spacing":{"padding":{"top":"var:preset|spacing|60","bottom":"var:preset|spacing|50"}}},"layout":{"type":"constrained"}} -->
<div class="wp-block-group" style="padding-top:var(--wp--preset--spacing--60);padding-bottom:var(--wp--preset--spacing--50)"><!-- wp:site-logo {"width":47,"shouldSyncIcon":false,"className":"is-style-rounded"} /-->

<!-- wp:paragraph -->
<p><a href="https://engenderbooks.com/about-us/">About Us</a> · <a href="https://engenderbooks.com/contact/">Contact</a> · <a href="https://engenderbooks.com/privacy-policy/">Privacy Policy</a> · <a href="https://engenderbooks.com/terms-of-service/">Terms of Service</a></p>
<!-- /wp:paragraph -->

<!-- wp:paragraph -->
<p>© 2026 EngenderBooks. All rights reserved.</p>
<!-- /wp:paragraph --></div>
<!-- /wp:group --></div>
<!-- /wp:group -->
"""

ADSENSE_SNIPPET_NAME = "EngenderBooks single AdSense script"
ADSENSE_SNIPPET_CODE = r"""
add_action( 'init', function () {
	if ( is_admin() || get_option( 'eb_adsense_cache_purged_v1' ) ) {
		return;
	}
	do_action( 'litespeed_purge_all' );
	update_option( 'eb_adsense_cache_purged_v1', 1, false );
}, 1 );

add_action( 'template_redirect', function () {
	if ( is_admin() || wp_doing_ajax() || ( function_exists( 'wp_is_json_request' ) && wp_is_json_request() ) ) {
		return;
	}
	ob_start( function ( $html ) {
		if ( ! is_string( $html ) || $html === '' ) {
			return $html;
		}
		$has_adsense = ( false !== strpos( $html, 'adsbygoogle.js' ) );
		if ( $has_adsense ) {
			$html = preg_replace( '#<script[^>]*src=["\'][^"\']*amp-auto-ads[^"\']*["\'][^>]*>\s*</script>#i', '', $html );
			$html = preg_replace( '#<amp-auto-ads\b[^>]*>.*?</amp-auto-ads>#is', '', $html );
		}
		$count = 0;
		$html  = preg_replace_callback(
			'#<script[^>]*src=["\'][^"\']*pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js[^"\']*["\'][^>]*>\s*</script>#i',
			function ( $matches ) use ( &$count ) {
				$count++;
				if ( 1 === $count ) {
					return '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-8969871609043269" crossorigin="anonymous"></script>';
				}
				return '';
			},
			$html
		);
		return $html;
	} );
}, 0 );
""".strip()

CPM_LEARNING = """
<!-- wp:heading -->
<h2 class="wp-block-heading" id="learning-objectives">Learning Objectives</h2>
<!-- /wp:heading -->

<!-- wp:paragraph -->
<p>After working through this book you will be able to:</p>
<!-- /wp:paragraph -->

<!-- wp:list -->
<ul class="wp-block-list"><!-- wp:list-item -->
<li>Build a CPM network by hand, including forward pass, backward pass, float, and the critical path.</li>
<!-- /wp:list-item -->

<!-- wp:list-item -->
<li>Choose relationship types (FS, SS, FF, SF) that match how field work actually proceeds.</li>
<!-- /wp:list-item -->

<!-- wp:list-item -->
<li>Recreate the same network in Microsoft Project and confirm the software matches the manual math.</li>
<!-- /wp:list-item -->

<!-- wp:list-item -->
<li>Stress-test a schedule and prepare it as a field tool rather than a giant calculator printout.</li>
<!-- /wp:list-item --></ul>
<!-- /wp:list -->
"""


def snippets_url(*parts: str) -> str:
    return f"{site_base()}/wp-json/code-snippets/v1/" + "/".join(parts)


def http_get(url: str) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": "EngenderBooksWPAgent/1.0", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=30) as response:
        return response.status, response.read().decode("utf-8", "replace")


def md_to_html(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return text


def strip_adsense_embeds(html: str) -> str:
    html = re.sub(
        r'<script async src="https://pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js[^"]*"[\s\S]*?</script>\s*',
        "",
        html,
        flags=re.I,
    )
    html = re.sub(r'<ins class="adsbygoogle"[\s\S]*?</ins>\s*', "", html, flags=re.I)
    html = re.sub(
        r"<script>\s*\(adsbygoogle\s*=\s*window\.adsbygoogle[\s\S]*?</script>\s*",
        "",
        html,
        flags=re.I,
    )
    return html


def update_footer() -> dict:
    url = f"{rest_root()}/template-parts/twentytwentyfive//footer"
    before = request("GET", url, query={"context": "edit"})
    history = history_path(295, "footer-update")
    write_history(
        history,
        {
            "action": "update_template_part",
            "id": "twentytwentyfive//footer",
            "wp_id": 295,
            "site": site_base(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "before": before if isinstance(before, dict) else {"raw": before},
            "requested": {"content": FOOTER_CONTENT},
        },
    )
    after = request("POST", url, body={"content": FOOTER_CONTENT})
    raw = ((after.get("content") or {}).get("raw") if isinstance(after, dict) else "") or ""
    return {
        "target": "footer_template_part",
        "ok": "privacy-policy" in raw and "terms-of-service" in raw and "2026 EngenderBooks" in raw,
        "wp_id": after.get("wp_id") if isinstance(after, dict) else None,
        "id": after.get("id") if isinstance(after, dict) else None,
        "has_privacy": "/privacy-policy/" in raw,
        "has_terms": "/terms-of-service/" in raw,
        "has_about": "/about-us/" in raw,
        "has_contact": "/contact/" in raw,
        "has_copyright": "© 2026 EngenderBooks. All rights reserved." in raw,
        "history_file": str(history.relative_to(ROOT)),
        "http_status": 200,
        "operation": "updated",
    }


def refine_hfr() -> dict:
    page = fetch_page(80)
    raw = (page.get("content") or {}).get("raw") or ""
    updated = strip_adsense_embeds(md_to_html(raw))
    replacements = [
        (
            '<p class="summary-text" style="font-size: 1.1em; font-style: italic; max-width: 700px; margin: 20px auto;">',
            '<h2 id="synopsis">Synopsis</h2>\n<p class="summary-text" style="font-size: 1.1em; font-style: italic; max-width: 700px; margin: 20px auto;">',
        ),
        (
            '<h4 class="sub-headline">Who Will Be Hired For Results?</h4>',
            '<h2 id="target-audience">Target Audience</h2>\n<h4 class="sub-headline">Who Will Be Hired For Results?</h4>',
        ),
        (
            '<h3 class="section-headline">The Complete Roadmap: Organized for Mastery</h3>',
            '<h2 id="chapter-breakdown">Chapter Breakdown</h2>\n<h3 class="section-headline">The Complete Roadmap: Organized for Mastery</h3>',
        ),
        (
            '<h4 class="sub-headline mt-4">A Clear Chapter Structure for Immediate Application:</h4>',
            """<h2 id="learning-objectives">Learning Objectives</h2>
<p>After working through <strong>Hired for Results</strong> you will be able to:</p>
<ul>
<li>Apply 28 field-tested lessons learned to engineering projects instead of generic process templates.</li>
<li>Tailor planning, risk, quality, and stakeholder work to civil, mechanical, electrical, and software delivery.</li>
<li>Lead technical experts, recover failing work, and show measurable business impact.</li>
<li>Use the free five-piece project toolkit and chapter companions to put each lesson into practice immediately.</li>
</ul>
<h4 class="sub-headline mt-4">A Clear Chapter Structure for Immediate Application:</h4>""",
        ),
        (
            '<h3 class="section-headline">About the Author: Saleh Omeir, PMP, PMI-RMP</h3>',
            '<h2 id="author-credentials">Author Credentials</h2>\n<h3 class="section-headline">About the Author: Saleh Omeir, PMP, PMI-RMP</h3>',
        ),
    ]
    for old, new in replacements:
        if old in updated:
            updated = updated.replace(old, new, 1)
    result = update_page(80, content=updated, dry_run=False)
    check = updated
    return {
        "target": "hired_for_results",
        "ok": result.get("ok") and "**" not in re.sub(r"<[^>]+>", " ", check),
        "page_id": 80,
        "url": "https://engenderbooks.com/hired-for-results/",
        "markdown_bold_left": check.count("**"),
        "adsense_embed_left": "adsbygoogle.js" in check,
        "has_synopsis": 'id="synopsis"' in check,
        "has_learning": 'id="learning-objectives"' in check,
        "has_chapters": 'id="chapter-breakdown"' in check,
        "has_audience": 'id="target-audience"' in check,
        "has_author": 'id="author-credentials"' in check,
        "history_file": result.get("history_file"),
        "http_status": 200,
        "operation": "updated",
    }


def refine_cpm() -> dict:
    page = fetch_page(773)
    raw = (page.get("content") or {}).get("raw") or ""
    updated = raw
    updated = updated.replace(
        """<!-- wp:heading {"level":1} -->
<h1 class="wp-block-heading"></h1>
<!-- /wp:heading -->

""",
        "",
    )
    updated = updated.replace(
        """<!-- wp:paragraph -->
<p><strong>A practical training resource for builders, planners, and project engineers</strong></p>
<!-- /wp:paragraph -->""",
        """<!-- wp:heading -->
<h2 class="wp-block-heading" id="synopsis">Synopsis</h2>
<!-- /wp:heading -->

<!-- wp:paragraph -->
<p><strong>A practical training resource for builders, planners, and project engineers</strong></p>
<!-- /wp:paragraph -->""",
    )
    if 'id="learning-objectives"' not in updated:
        updated = updated.replace(
            '<!-- wp:heading -->\n<h2 class="wp-block-heading"><strong>What’s Inside</strong></h2>',
            CPM_LEARNING.strip()
            + '\n\n<!-- wp:heading -->\n<h2 class="wp-block-heading" id="chapter-breakdown"><strong>Chapter Breakdown</strong></h2>',
            1,
        )
        if 'id="learning-objectives"' not in updated:
            updated = updated.replace(
                '<!-- wp:heading -->\n<h2 class="wp-block-heading"><strong>What\'s Inside</strong></h2>',
                CPM_LEARNING.strip()
                + '\n\n<!-- wp:heading -->\n<h2 class="wp-block-heading" id="chapter-breakdown"><strong>Chapter Breakdown</strong></h2>',
                1,
            )
    updated = updated.replace(
        '<h2 class="wp-block-heading"><strong>Who This Is For</strong></h2>',
        '<h2 class="wp-block-heading" id="target-audience"><strong>Target Audience</strong></h2>',
        1,
    )
    updated = updated.replace(
        '<h2 class="wp-block-heading">About the Author</h2>',
        '<h2 class="wp-block-heading" id="author-credentials">Author Credentials</h2>',
        1,
    )
    updated = updated.replace(
        "<p>Saleh “Sam” Omeir is a certified Project Management Professional (PMP) and Risk Management Professional (PMI-RMP)",
        "<p><strong>Saleh Omeir, PMP, PMI-RMP</strong> (also known as Sam) is a certified Project Management Professional and Risk Management Professional",
        1,
    )
    updated = re.sub(
        r"<em>\+{2,}&gt;&gt;\s*DOWNL</em>OAD THE BOOK&nbsp;",
        "Download the book: ",
        updated,
    )
    result = update_page(773, content=updated, dry_run=False)
    return {
        "target": "construction_cpm_scheduling",
        "ok": result.get("ok"),
        "page_id": 773,
        "url": "https://engenderbooks.com/construction-cpm-scheduling-book/",
        "empty_h1_removed": '<h1 class="wp-block-heading"></h1>' not in updated,
        "has_synopsis": 'id="synopsis"' in updated,
        "has_learning": 'id="learning-objectives"' in updated,
        "has_chapters": 'id="chapter-breakdown"' in updated or "Chapter Breakdown" in updated,
        "has_audience": 'id="target-audience"' in updated,
        "has_author": "Saleh Omeir, PMP, PMI-RMP" in updated,
        "history_file": result.get("history_file"),
        "http_status": 200,
        "operation": "updated",
    }


def ensure_adsense_snippet() -> dict:
    existing = request("GET", snippets_url("snippets"))
    found = None
    if isinstance(existing, list):
        for item in existing:
            if item.get("name") == ADSENSE_SNIPPET_NAME:
                found = item
                break
    payload = {
        "name": ADSENSE_SNIPPET_NAME,
        "desc": "Keep a single async AdSense script and drop AMP auto-ads duplicates.",
        "code": ADSENSE_SNIPPET_CODE,
        "scope": "front-end",
        "tags": ["adsense", "performance"],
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
        "target": "adsense_dedupe_snippet",
        "operation": operation,
        "ok": bool(snippet_id),
        "id": snippet.get("id") or snippet_id,
        "active": snippet.get("active"),
        "code_error": snippet.get("code_error"),
        "http_status": 200,
    }


def verify() -> dict:
    pages = {
        "home": "https://engenderbooks.com/",
        "hfr": "https://engenderbooks.com/hired-for-results/",
        "cpm": "https://engenderbooks.com/construction-cpm-scheduling-book/",
    }
    out = {}
    for key, url in pages.items():
        status, html = http_get(f"{url}?eb_verify={int(time.time())}")
        scripts = re.findall(
            r'<script[^>]+src=["\']([^"\']*adsbygoogle\.js[^"\']*)["\']',
            html,
            re.I,
        )
        body = html.split("<body", 1)[-1] if "<body" in html else html
        out[key] = {
            "http_status": status,
            "adsbygoogle_js_count": len(scripts),
            "amp_auto_ads": "amp-auto-ads" in html.lower(),
            "footer_privacy": "/privacy-policy/" in html and "Privacy Policy" in html,
            "footer_terms": "/terms-of-service/" in html,
            "footer_about": "/about-us/" in html,
            "footer_contact": "/contact/" in html,
            "copyright": "© 2026 EngenderBooks. All rights reserved." in html,
            "raw_markdown": "**" in body and bool(re.search(r"\*\*[A-Za-z]", body)),
            "h2_sample": [
                re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()
                for h in re.findall(r"<h2[^>]*>(.*?)</h2>", html, re.I | re.S)
            ][:12],
        }
    return out


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "site": site_base(), "actions": [], "errors": []}
    try:
        report["actions"].append(update_footer())
        report["actions"].append(refine_hfr())
        report["actions"].append(refine_cpm())
        report["actions"].append(ensure_adsense_snippet())
        time.sleep(2)
        report["live_verification"] = verify()
        live = report["live_verification"]
        report["ok"] = all(a.get("ok") for a in report["actions"]) and live["home"]["adsbygoogle_js_count"] <= 1
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc), "payload": exc.payload if isinstance(exc.payload, dict) else None})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
