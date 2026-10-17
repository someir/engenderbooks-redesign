#!/usr/bin/env python3
"""Homepage mobile perf: dequeue unused JS, image dimensions, font-display swap."""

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
    site_base,
    snapshot_page,
    update_page,
    write_history,
)

CONTENT = Path(__file__).resolve().parent / "content" / "home-modern.html"
NOTE = ROOT / "audit" / "mobile-perf.md"
PAGE_ID = 8
SNIPPET_NAME = "EngenderBooks mobile performance"
SNIPPET_CODE = r"""
add_filter( 'wp_get_global_stylesheet', function ( $css ) {
	if ( ! is_string( $css ) ) {
		return $css;
	}
	return str_replace( 'font-display:fallback', 'font-display:swap', $css );
} );

add_action( 'wp_head', function () {
	$platypi = esc_url( get_theme_file_uri( 'assets/fonts/platypi/Platypi-VariableFont_wght.woff2' ) );
	$platypi_i = esc_url( get_theme_file_uri( 'assets/fonts/platypi/Platypi-Italic-VariableFont_wght.woff2' ) );
	$ysabeau = esc_url( get_theme_file_uri( 'assets/fonts/ysabeau-office/YsabeauOffice-VariableFont_wght.woff2' ) );
	$ysabeau_i = esc_url( get_theme_file_uri( 'assets/fonts/ysabeau-office/YsabeauOffice-Italic-VariableFont_wght.woff2' ) );
	echo '<style id="eb-font-display-swap">@font-face{font-family:Platypi;font-style:normal;font-weight:300 800;font-display:swap;src:url("' . $platypi . '") format("woff2")}@font-face{font-family:Platypi;font-style:italic;font-weight:300 800;font-display:swap;src:url("' . $platypi_i . '") format("woff2")}@font-face{font-family:"Ysabeau Office";font-style:normal;font-weight:100 900;font-display:swap;src:url("' . $ysabeau . '") format("woff2")}@font-face{font-family:"Ysabeau Office";font-style:italic;font-weight:100 900;font-display:swap;src:url("' . $ysabeau_i . '") format("woff2")}</style>' . "\n";
}, 1 );

add_action( 'template_redirect', function () {
	ob_start( static function ( $html ) {
		if ( ! is_string( $html ) ) {
			return $html;
		}
		return str_ireplace( 'font-display:fallback', 'font-display:swap', $html );
	} );
}, 1 );

add_action( 'wp_enqueue_scripts', function () {
	if ( is_admin() ) {
		return;
	}
	wp_dequeue_script( 'jquery-migrate' );
	wp_deregister_script( 'jquery-migrate' );

	if ( ! is_front_page() && ! is_page( 8 ) ) {
		return;
	}

	foreach ( array(
		'contact-form-7',
		'swv',
		'wpcf7-recaptcha',
		'wpforms',
		'wpforms-modern',
		'wpforms-lite',
		'googlesitekit-events-provider-contact-form-7',
		'googlesitekit-events-provider-wpforms',
		'wordfence-ls',
		'wordfence-ls-admin',
		'jquery',
		'jquery-core',
		'jquery-migrate',
	) as $handle ) {
		wp_dequeue_script( $handle );
		wp_deregister_script( $handle );
	}

	foreach ( array( 'contact-form-7', 'wpforms-full', 'wpforms-modern', 'wpforms' ) as $handle ) {
		wp_dequeue_style( $handle );
		wp_deregister_style( $handle );
	}
}, 999 );

add_action( 'init', function () {
	if ( get_option( 'eb_perf_cache_cleared_v2' ) ) {
		return;
	}
	if ( function_exists( 'wp_cache_clear_cache' ) ) {
		wp_cache_clear_cache();
	}
	if ( function_exists( 'wp_cache_post_change' ) ) {
		wp_cache_post_change( 8 );
	}
	update_option( 'eb_perf_cache_cleared_v2', 1, false );
}, 1 );

add_filter( 'style_loader_tag', function ( $html, $handle ) {
	if ( ! is_front_page() && ! is_page( 8 ) ) {
		return $html;
	}
	if ( 'twentytwentyfive-style' !== $handle && 'contact-form-7' !== $handle ) {
		return $html;
	}
	if ( false !== strpos( $html, 'onload=' ) ) {
		return $html;
	}
	$html = preg_replace( '/\s+media=([\'"])[^\'"]*\1/', '', $html, 1 );
	$html = preg_replace( '/rel=([\'"])stylesheet\1/', 'rel="stylesheet" media="print" onload="this.media=\'all\'"', $html, 1 );
	return $html;
}, 10, 2 );
""".strip()


def snippets_url(*parts: str) -> str:
    return f"{site_base()}/wp-json/code-snippets/v1/" + "/".join(parts)


def http_get(url: str) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": "EngenderBooksWPAgent/1.0", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=30) as response:
        return response.status, response.read().decode("utf-8", "replace")


def snapshot_homepage() -> dict:
    before = fetch_page(PAGE_ID)
    path = history_path(PAGE_ID, "mobile-perf-predeploy")
    write_history(
        path,
        {
            "action": "mobile_perf_predeploy_snapshot",
            "page_id": PAGE_ID,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "before": snapshot_page(before),
            "restore": f"python3 code/wp_agent.py restore --log {path.relative_to(ROOT)} --yes",
        },
    )
    return {"ok": True, "history_file": str(path.relative_to(ROOT)), "restore": f"python3 code/wp_agent.py restore --log {path.relative_to(ROOT)} --yes"}


def upsert_snippet() -> dict:
    existing = request("GET", snippets_url("snippets"))
    found = None
    for item in existing or []:
        if item.get("name") == SNIPPET_NAME:
            found = item
            break
    payload = {
        "name": SNIPPET_NAME,
        "desc": "Homepage: dequeue unused JS/CSS, font-display:swap, defer theme CSS.",
        "code": SNIPPET_CODE,
        "scope": "front-end",
        "active": True,
        "priority": 1,
        "tags": ["performance", "mobile"],
    }
    if found:
        snippet = request("PUT", snippets_url("snippets", str(found["id"])), body=payload)
        op = "updated"
    else:
        snippet = request("POST", snippets_url("snippets"), body=payload)
        op = "created"
    sid = snippet.get("id") or (found or {}).get("id")
    if sid and not snippet.get("active"):
        snippet = request("POST", snippets_url("snippets", str(sid), "activate"), body={})
    return {"ok": bool(sid) and not snippet.get("code_error"), "id": sid, "operation": op, "code_error": snippet.get("code_error"), "active": snippet.get("active")}


def verify() -> dict:
    status, html = http_get(f"https://engenderbooks.com/?eb_perf={int(time.time())}")
    imgs = re.findall(r"<img\b[^>]*>", html, re.I)
    content_imgs = [t for t in imgs if "16.webp" in t or "cover-page-original" in t or "author-photo" in t]
    sized = [t for t in content_imgs if re.search(r"\bwidth=", t, re.I) and re.search(r"\bheight=", t, re.I)]
    scripts = re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', html, re.I)
    styles = re.findall(r'<link[^>]+rel=["\']stylesheet["\'][^>]*>', html, re.I)
    return {
        "http_status": status,
        "content_images": len(content_imgs),
        "content_images_with_size": len(sized),
        "cf7_css": any("contact-form-7" in t for t in styles),
        "cf7_js": any("contact-form-7" in s for s in scripts),
        "jquery_migrate": any("jquery-migrate" in s for s in scripts),
        "sitekit_cf7": any("events-provider-contact-form-7" in s for s in scripts),
        "sitekit_wpforms": any("events-provider-wpforms" in s for s in scripts),
        "font_display_swap": "font-display:swap" in html or "font-display: swap" in html,
        "theme_css_deferred": any("twentytwentyfive/style.css" in t and "media=\"print\"" in t for t in styles)
        or any("twentytwentyfive/style.css" in t and "media='print'" in t for t in styles),
        "jquery_in_head": "jquery.min.js" in html.split("<body", 1)[0] if "<body" in html else False,
    }


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "actions": [], "errors": [], "warnings": []}
    try:
        snap = snapshot_homepage()
        report["actions"].append({"target": "snapshot", **snap})
        content = CONTENT.read_text(encoding="utf-8")
        update = update_page(PAGE_ID, content=content, dry_run=False)
        report["actions"].append({"target": "page_8", "ok": update.get("ok"), "history_file": update.get("history_file")})
        snippet = upsert_snippet()
        report["actions"].append({"target": "perf_snippet", **snippet})
        time.sleep(2)
        live = verify()
        report["live_verification"] = live
        NOTE.write_text(
            "\n".join(
                [
                    "# Mobile performance",
                    "",
                    f"- Deployed: {datetime.now(timezone.utc).isoformat()}",
                    f"- Rollback page 8: `{snap.get('history_file')}`",
                    f"- Restore: `{snap.get('restore')}`",
                    f"- Snippet: {snippet.get('id')} ({snippet.get('operation')})",
                    f"- Live HTTP: {live.get('http_status')}",
                    "",
                    "Dequeued on homepage: Contact Form 7 CSS/JS, WPForms, jQuery + Migrate, Site Kit CF7/WPForms event providers.",
                    "jQuery Migrate is deregistered site-wide. Theme style.css deferred via media=print onload.",
                    "Platypi / Ysabeau Office font-display forced to swap. Homepage covers and author photo have width/height.",
                    "",
                    "Wordfence is not installed. WPForms frontend was not present on the homepage before this change.",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        report["rollback"] = snap
        report["ok"] = (
            update.get("ok")
            and snippet.get("ok")
            and live.get("http_status") == 200
            and live.get("content_images_with_size") >= 3
        )
        if live.get("cf7_css") or live.get("cf7_js"):
            report["warnings"].append("CF7 assets still present on homepage.")
        if not live.get("font_display_swap"):
            report["warnings"].append("font-display:swap not visible in HTML.")
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc)})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
