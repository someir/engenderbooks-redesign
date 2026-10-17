#!/usr/bin/env python3
"""Keep one AdSense loader in wp_head; disable IHAF and Site Kit duplicates."""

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
    history_path,
    load_env_file,
    request,
    site_base,
    write_history,
)

PUB = "ca-pub-8969871609043269"
CLEAN_TAG = (
    f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js'
    f'?client={PUB}" crossorigin="anonymous"></script>'
)
SNIPPET_7_CODE = r"""
add_action( 'wp_head', function () {
	echo '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-8969871609043269" crossorigin="anonymous"></script>' . "\n";
}, 5 );

add_action( 'template_redirect', function () {
	if ( is_admin() || wp_doing_ajax() || ( function_exists( 'wp_is_json_request' ) && wp_is_json_request() ) ) {
		return;
	}
	ob_start( function ( $html ) {
		if ( ! is_string( $html ) || $html === '' ) {
			return $html;
		}
		$html = preg_replace( '#<script[^>]*src=["\'][^"\']*amp-auto-ads[^"\']*["\'][^>]*>\s*</script>#i', '', $html );
		$html = preg_replace( '#<amp-auto-ads\b[^>]*>.*?</amp-auto-ads>#is', '', $html );
		$html = preg_replace(
			'#<script[^>]*src=["\'][^"\']*pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js[^"\']*["\'][^>]*>\s*</script>#i',
			'',
			$html
		);
		$tag = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-8969871609043269" crossorigin="anonymous"></script>';
		if ( preg_match( '/<head[^>]*>/i', $html ) ) {
			$html = preg_replace( '/<head[^>]*>/i', '$0' . "\n" . $tag, $html, 1 );
		} else {
			$html = $tag . $html;
		}
		return $html;
	} );
}, 0 );
""".strip()

APPLY_NAME = "EngenderBooks AdSense source disable (one-shot)"
APPLY_CODE = r"""
add_action( 'init', function () {
	if ( get_option( 'eb_adsense_dedup_applied_v1' ) ) {
		return;
	}
	$header = get_option( 'ihaf_insert_header', '' );
	if ( is_string( $header ) && $header !== '' ) {
		update_option( 'eb_backup_ihaf_insert_header', $header, false );
		update_option(
			'ihaf_insert_header',
			'<meta name="google-site-verification" content="-m_IJwhz1we9kDhZN1CCWfQ0u7c8jLuPqBFe_aqDbWY" />',
			false
		);
	}
	$body = get_option( 'ihaf_insert_body', '' );
	if ( is_string( $body ) && $body !== '' ) {
		update_option( 'eb_backup_ihaf_insert_body', $body, false );
		update_option( 'ihaf_insert_body', '', false );
	}
	$gs = get_option( 'googlesitekit_adsense_settings' );
	if ( is_array( $gs ) ) {
		update_option( 'eb_backup_googlesitekit_adsense_settings', $gs, false );
		$gs['useSnippet'] = false;
		update_option( 'googlesitekit_adsense_settings', $gs, false );
	}
	if ( function_exists( 'do_action' ) ) {
		do_action( 'litespeed_purge_all' );
	}
	update_option( 'eb_adsense_dedup_applied_v1', 1, false );
}, 0 );
""".strip()


def snippets_url(*parts: str) -> str:
    return f"{site_base()}/wp-json/code-snippets/v1/" + "/".join(parts)


def http_get(url: str) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": "EngenderBooksWPAgent/1.0", "Cache-Control": "no-cache"})
    with urlopen(req, timeout=30) as response:
        return response.status, response.read().decode("utf-8", "replace")


def upsert_snippet(name: str, payload: dict) -> dict:
    existing = request("GET", snippets_url("snippets"))
    found = None
    if isinstance(existing, list):
        for item in existing:
            if item.get("name") == name:
                found = item
                break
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
        "name": name,
        "operation": operation,
        "id": snippet.get("id") or snippet_id,
        "active": snippet.get("active"),
        "code_error": snippet.get("code_error"),
        "ok": bool(snippet_id) and not snippet.get("code_error"),
    }


def deactivate_named(name: str) -> dict:
    existing = request("GET", snippets_url("snippets"))
    for item in existing or []:
        if item.get("name") == name and item.get("id"):
            out = request("POST", snippets_url("snippets", str(item["id"]), "deactivate"), body={})
            return {"name": name, "id": item["id"], "active": out.get("active"), "ok": True}
    return {"name": name, "ok": False, "error": "not found"}


def snapshot_snippet(snippet_id: int, action: str) -> str:
    before = request("GET", snippets_url("snippets", str(snippet_id)))
    path = history_path(snippet_id, action)
    write_history(
        path,
        {
            "action": "snapshot_snippet",
            "snippet_id": snippet_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "before": before,
        },
    )
    return str(path.relative_to(ROOT))


def try_site_kit_disable() -> dict:
    url = f"{site_base()}/wp-json/google-site-kit/v1/modules/adsense/data/settings"
    current = request("GET", url)
    path = history_path(0, "site-kit-adsense-settings-pre-dedup")
    write_history(path, {"action": "snapshot_site_kit_adsense", "before": current})
    body = dict(current) if isinstance(current, dict) else {}
    body["useSnippet"] = False
    try:
        after = request("POST", url, body={"data": body})
        return {"ok": True, "via": "data-wrapper", "useSnippet": (after or {}).get("useSnippet"), "history_file": str(path.relative_to(ROOT))}
    except WPAgentError:
        pass
    try:
        after = request("POST", url, body=body)
        return {"ok": True, "via": "flat", "useSnippet": (after or {}).get("useSnippet"), "history_file": str(path.relative_to(ROOT))}
    except WPAgentError as exc:
        return {"ok": False, "error": str(exc), "history_file": str(path.relative_to(ROOT)), "fallback": "option update via snippet"}


def verify() -> dict:
    status, html = http_get(f"https://engenderbooks.com/?eb_ads_verify={int(time.time())}")
    head, body = html, ""
    low = html.lower()
    if "<body" in low:
        idx = low.find("<body")
        head, body = html[:idx], html[idx:]
    scripts = re.findall(
        r'<script[^>]+src=["\']([^"\']*adsbygoogle\.js[^"\']*)["\']',
        html,
        re.I,
    )
    head_scripts = re.findall(
        r'<script[^>]+src=["\']([^"\']*adsbygoogle\.js[^"\']*)["\']',
        head,
        re.I,
    )
    return {
        "http_status": status,
        "adsbygoogle_js_count": len(scripts),
        "adsbygoogle_js_in_head": len(head_scripts),
        "pub_id_total": html.count(PUB),
        "pub_id_in_head": head.count(PUB),
        "pub_id_in_body": body.count(PUB),
        "amp_auto_ads": "amp-auto-ads" in html.lower(),
        "body_display_unit": "data-ad-slot=\"7919056804\"" in html,
        "clean_tag_in_head": CLEAN_TAG in head or (
            "adsbygoogle.js?client=" + PUB in head and "crossorigin=\"anonymous\"" in head
        ),
        "script_srcs": scripts,
    }


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "site": site_base(), "actions": [], "errors": [], "warnings": []}
    try:
        report["actions"].append({"target": "snapshot_snippet_7", "history_file": snapshot_snippet(7, "pre-adsense-dedup")})
        report["actions"].append({"target": "site_kit_settings", **try_site_kit_disable()})

        apply = upsert_snippet(
            APPLY_NAME,
            {
                "name": APPLY_NAME,
                "desc": "One-shot: backup and clear duplicate IHAF/Site Kit AdSense injectors.",
                "code": APPLY_CODE,
                "scope": "global",
                "active": True,
                "priority": 0,
                "tags": ["adsense"],
            },
        )
        report["actions"].append({"target": "oneshot_disable", **apply})

        s7 = upsert_snippet(
            "EngenderBooks single AdSense script",
            {
                "name": "EngenderBooks single AdSense script",
                "desc": "Exactly one async AdSense loader in wp_head; strip leftover loaders and AMP auto-ads.",
                "code": SNIPPET_7_CODE,
                "scope": "front-end",
                "active": True,
                "priority": 1,
                "tags": ["adsense"],
            },
        )
        report["actions"].append({"target": "snippet_7", **s7})

        report["actions"].append({"target": "deactivate_probe", **deactivate_named("EngenderBooks AdSense source probe")})

        time.sleep(2)
        live = verify()
        report["live_verification"] = live
        if live.get("adsbygoogle_js_count") != 1:
            report["warnings"].append({"adsbygoogle_js_count": live.get("adsbygoogle_js_count")})
        if live.get("adsbygoogle_js_in_head") != 1:
            report["warnings"].append("Loader is not uniquely in <head>.")
        if live.get("amp_auto_ads"):
            report["warnings"].append("AMP auto-ads still present.")
        report["ok"] = (
            live.get("http_status") == 200
            and live.get("adsbygoogle_js_count") == 1
            and live.get("adsbygoogle_js_in_head") == 1
            and not live.get("amp_auto_ads")
        )
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc)})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
