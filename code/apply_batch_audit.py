#!/usr/bin/env python3
"""Batch audit: image dimensions, snippets, consistency, site health."""

from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wp_agent import (  # noqa: E402
    ROOT,
    WPAgentError,
    emit,
    fetch_page,
    load_env_file,
    request,
    site_base,
    update_page,
)

PAGES = [
    {"id": 8, "name": "Home", "url": "https://engenderbooks.com/"},
    {"id": 941, "name": "About Us", "url": "https://engenderbooks.com/about-us/"},
    {"id": 99, "name": "About the Author", "url": "https://engenderbooks.com/about-the-author/"},
    {"id": 80, "name": "HIRED FOR RESULTS", "url": "https://engenderbooks.com/hired-for-results/"},
    {"id": 773, "name": "Construction CPM", "url": "https://engenderbooks.com/construction-cpm-scheduling-book/"},
]
CONSISTENCY_PAGES = PAGES + [
    {"id": 12, "name": "Contact", "url": "https://engenderbooks.com/contact/"},
]
UA = "EngenderBooksWPAgent/1.0"
# User-approved display size; file is 1128x760 (same aspect ratio).
KEEP_DECLARED = {
    "https://engenderbooks.com/wp-content/uploads/2025/10/author-photo.webp": (792, 533),
}


class ImgParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.imgs: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "img":
            return
        d = {k.lower(): (v or "") for k, v in attrs}
        self.imgs.append(
            {
                "src": d.get("src", ""),
                "alt": d.get("alt", ""),
                "width": d.get("width", ""),
                "height": d.get("height", ""),
            }
        )


def http_get(url: str) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    with urlopen(req, timeout=30) as response:
        return response.status, response.read().decode("utf-8", "replace")


def http_bytes(url: str) -> bytes:
    req = Request(url, headers={"User-Agent": UA})
    with urlopen(req, timeout=30) as response:
        return response.read()


def png_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def gif_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 10 or data[:6] not in (b"GIF87a", b"GIF89a"):
        return None
    return int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little")


def jpeg_size(data: bytes) -> tuple[int, int] | None:
    if data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or (0xD0 <= marker <= 0xD9):
            i += 2
            continue
        if i + 4 > len(data):
            break
        seglen = int.from_bytes(data[i + 2 : i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 9 <= len(data):
                return int.from_bytes(data[i + 7 : i + 9], "big"), int.from_bytes(data[i + 5 : i + 7], "big")
            return None
        i += 2 + seglen
    return None


def webp_size(data: bytes) -> tuple[int, int] | None:
    if data[0:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None
    i = 12
    while i + 8 <= len(data):
        chunk = data[i : i + 4]
        size = int.from_bytes(data[i + 4 : i + 8], "little")
        payload = data[i + 8 : i + 8 + size]
        if chunk == b"VP8X" and len(payload) >= 10:
            w = 1 + int.from_bytes(payload[4:7], "little")
            h = 1 + int.from_bytes(payload[7:10], "little")
            return w, h
        if chunk == b"VP8 " and len(payload) >= 10:
            w = int.from_bytes(payload[6:8], "little") & 0x3FFF
            h = int.from_bytes(payload[8:10], "little") & 0x3FFF
            return w, h
        if chunk == b"VP8L" and len(payload) >= 5:
            b0, b1, b2, b3 = payload[1:5]
            w = 1 + (((b1 & 0x3F) << 8) | b0)
            h = 1 + (((b3 & 0x0F) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6))
            return w, h
        i += 8 + size + (size & 1)
    return None


def svg_size(data: bytes) -> tuple[int, int] | None:
    text = data[:4000].decode("utf-8", "replace")
    wm = re.search(r'\bwidth=["\'](\d+)', text)
    hm = re.search(r'\bheight=["\'](\d+)', text)
    if wm and hm:
        return int(wm.group(1)), int(hm.group(1))
    vb = re.search(r'viewBox=["\']\s*[\d.]+\s+[\d.]+\s+([\d.]+)\s+([\d.]+)', text)
    if vb:
        return int(float(vb.group(1))), int(float(vb.group(2)))
    return None


def image_size(url: str, cache: dict) -> tuple[int, int] | None:
    key = url.split("?")[0]
    if key in cache:
        return cache[key]
    try:
        data = http_bytes(key)
    except Exception:
        cache[key] = None
        return None
    size = png_size(data) or jpeg_size(data) or webp_size(data) or gif_size(data) or svg_size(data)
    cache[key] = size
    return size


def parse_int(value: str) -> int | None:
    if not value:
        return None
    m = re.match(r"^\d+", value.strip())
    return int(m.group(0)) if m else None


def same_ratio(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return abs(a[0] / a[1] - b[0] / b[1]) < 0.02


def snippets_url(*parts: str) -> str:
    return f"{site_base()}/wp-json/code-snippets/v1/" + "/".join(parts)


def raw_content(page: dict) -> str:
    content = page.get("content") or {}
    if isinstance(content, dict):
        return content.get("raw") or content.get("rendered") or ""
    return str(content)


def replace_img_dims(html: str, src: str, width: int, height: int) -> str:
    def repl(match: re.Match[str]) -> str:
        tag = match.group(0)
        if src not in tag:
            return tag
        closing = " />" if tag.rstrip().endswith("/>") or "/ >" in tag[-4:] or tag.rstrip().endswith("/ >") else ">"
        body = re.sub(r"\s*/?\s*>$", "", tag)
        body = re.sub(r"\s+/\s+width=", " width=", body, flags=re.I)
        if re.search(r"\bwidth=", body, re.I):
            body = re.sub(r'\bwidth=(["\']?)\d+\1', f'width="{width}"', body, count=1, flags=re.I)
        else:
            body += f' width="{width}"'
        if re.search(r"\bheight=", body, re.I):
            body = re.sub(r'\bheight=(["\']?)\d+\1', f'height="{height}"', body, count=1, flags=re.I)
        else:
            body += f' height="{height}"'
        return body + closing

    return re.sub(r"<img\b[^>]*>", repl, html, flags=re.I)


def audit_images() -> dict:
    size_cache: dict = {}
    rows: list[dict] = []
    page_fixes: dict[int, str] = {}
    raw_pages: dict[int, str] = {}

    for spec in PAGES:
        page = fetch_page(spec["id"])
        raw = raw_content(page)
        raw_pages[spec["id"]] = raw
        status, html = http_get(spec["url"] + ("" if spec["url"].endswith("/") else "/") )
        parser = ImgParser()
        parser.feed(html)
        seen = set()
        for img in parser.imgs:
            src = urljoin(spec["url"], img["src"])
            key = (spec["id"], src.split("?")[0], img["width"], img["height"])
            if key in seen:
                continue
            seen.add(key)
            actual = image_size(src, size_cache)
            declared_w = parse_int(img["width"])
            declared_h = parse_int(img["height"])
            declared = (declared_w, declared_h) if declared_w and declared_h else None
            canon = src.split("?")[0]
            status_label = "missing_file"
            action = "none"
            if actual is None:
                status_label = "could_not_read"
            elif declared is None:
                status_label = "missing_attrs"
                if canon in raw:
                    action = "fix"
            elif declared == actual:
                status_label = "correct"
            elif canon in KEEP_DECLARED and declared == KEEP_DECLARED[canon] and same_ratio(declared, actual):
                status_label = "kept_display_size"
            elif same_ratio(declared, actual) and "favicon" in canon:
                status_label = "correct_display_thumb"
            elif same_ratio(declared, actual):
                status_label = "same_ratio_mismatch"
                if canon in raw:
                    action = "fix"
            else:
                status_label = "mismatch"
                if canon in raw:
                    action = "fix"
            rows.append(
                {
                    "page_id": spec["id"],
                    "page": spec["name"],
                    "src": canon,
                    "file": canon.rsplit("/", 1)[-1],
                    "declared": declared,
                    "actual": actual,
                    "status": status_label,
                    "action": action,
                    "in_page_content": canon in raw,
                }
            )
            if action == "fix" and actual:
                current = page_fixes.get(spec["id"], raw_pages[spec["id"]])
                page_fixes[spec["id"]] = replace_img_dims(current, canon, actual[0], actual[1])

    updates = []
    for page_id, content in page_fixes.items():
        if content == raw_pages[page_id]:
            continue
        result = update_page(page_id, content=content, dry_run=False)
        updates.append({"page_id": page_id, "ok": result.get("ok"), "history_file": result.get("history_file")})
        for row in rows:
            if row["page_id"] == page_id and row["action"] == "fix":
                row["action"] = "fixed"
                row["declared"] = row["actual"]
                row["status"] = "fixed"

    # Keep local homepage source in sync if page 8 was fixed
    home_src = ROOT / "code" / "content" / "home-modern.html"
    if 8 in page_fixes and home_src.is_file():
        home_src.write_text(page_fixes[8], encoding="utf-8")

    return {"images": rows, "updates": updates}


def inventory_snippets() -> list[dict]:
    items = request("GET", snippets_url("snippets")) or []
    out = []
    for item in items:
        out.append(
            {
                "id": item.get("id"),
                "name": item.get("name"),
                "active": item.get("active"),
                "scope": item.get("scope"),
                "priority": item.get("priority"),
                "modified": item.get("modified") or item.get("updated"),
                "desc": item.get("desc") or "",
                "code_preview": (item.get("code") or "")[:240].replace("\n", " "),
            }
        )
    return out


def check_consistency() -> list[dict]:
    rows = []
    for spec in CONSISTENCY_PAGES:
        try:
            status, html = http_get(spec["url"])
        except Exception as exc:
            rows.append({"page": spec["name"], "url": spec["url"], "http": str(exc), "ok": False})
            continue
        footer_needles = {
            "About Us": "about-us" in html.lower() and "About Us" in html,
            "Contact": "/contact" in html.lower(),
            "Privacy": "privacy" in html.lower(),
            "Terms": "terms" in html.lower(),
            "Copyright 2026": "© 2026" in html or "&copy; 2026" in html,
        }
        sticky = "position:sticky" in html.replace(" ", "") or "position: sticky" in html
        header = "wp-block-template-part" in html and ("site-header" in html or "wp-block-navigation" in html)
        rows.append(
            {
                "page": spec["name"],
                "id": spec["id"],
                "url": spec["url"],
                "http": status,
                "footer": footer_needles,
                "footer_ok": all(footer_needles.values()),
                "sticky_header_css": sticky,
                "header_present": header,
            }
        )
    return rows


def site_health() -> dict:
    status, html = http_get(f"https://engenderbooks.com/?eb_health={int(time.time())}")
    ads = re.findall(r'adsbygoogle\.js\?client=ca-pub-8969871609043269', html)
    amp = "amp-auto-ads" in html
    meta_desc = re.search(r'<meta[^>]+name=["\']description["\'][^>]*>', html, re.I)
    og_desc = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]*>', html, re.I)
    canonical = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]*>', html, re.I)
    viewport = re.search(r'<meta[^>]+name=["\']viewport["\'][^>]*>', html, re.I)
    charset = re.search(r'<meta[^>]+charset=["\']?[^"\'>\s]+', html, re.I)
    jsonld = re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.I | re.S)
    types = []
    for block in jsonld:
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        graph = data.get("@graph") if isinstance(data, dict) else data
        nodes = graph if isinstance(graph, list) else [data]
        for node in nodes:
            if isinstance(node, dict) and node.get("@type"):
                types.append(node.get("@type"))
    desc_content = ""
    if meta_desc:
        m = re.search(r'content=["\']([^"\']+)', meta_desc.group(0))
        desc_content = m.group(1) if m else meta_desc.group(0)
    can_href = ""
    if canonical:
        m = re.search(r'href=["\']([^"\']+)', canonical.group(0))
        can_href = m.group(1) if m else ""
    return {
        "http": status,
        "html_bytes": len(html),
        "adsense_loader_count": len(ads),
        "amp_auto_ads": amp,
        "meta_description": desc_content,
        "has_meta_description": bool(meta_desc),
        "has_og_description": bool(og_desc),
        "canonical": can_href,
        "viewport": bool(viewport),
        "charset": bool(charset),
        "jsonld_blocks": len(jsonld),
        "schema_types": types,
        "fetched": datetime.now(timezone.utc).isoformat(),
    }


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def write_reports(images: dict, snippets: list[dict], consistency: list[dict], health: dict) -> None:
    now = datetime.now(timezone.utc).isoformat()
    img_rows = []
    for row in images["images"]:
        declared = "×".join(map(str, row["declared"])) if row["declared"] else "—"
        actual = "×".join(map(str, row["actual"])) if row["actual"] else "—"
        img_rows.append(
            [
                str(row["page_id"]),
                row["page"],
                row["file"],
                declared,
                actual,
                row["status"],
                row["action"],
            ]
        )
    img_md = [
        "# Image dimension audit",
        "",
        f"- Generated: {now}",
        f"- Pages: 8, 941, 99, 80, 773",
        "",
        md_table(["Page ID", "Page", "File", "Declared", "Actual", "Status", "Action"], img_rows),
        "",
        "Status key:",
        "- `correct` — attributes match the file.",
        "- `correct_display_thumb` — favicon/logo displayed smaller than the file, same aspect ratio (theme, not page content).",
        "- `kept_display_size` — author-photo.webp file is 1128×760; homepage keeps 792×533 per last approved display size (same ratio).",
        "- `fixed` — page content updated via REST to the file dimensions.",
        "- `mismatch` / `missing_attrs` — not in editable page content (theme/header/footer) or could not patch.",
        "",
    ]
    if images["updates"]:
        img_md.append("REST updates:")
        for upd in images["updates"]:
            img_md.append(f"- Page {upd['page_id']}: `{upd.get('history_file')}` ok={upd.get('ok')}")
        img_md.append("")
    (ROOT / "audit" / "image-dimension-audit.md").write_text("\n".join(img_md), encoding="utf-8")

    flags = []
    for item in snippets:
        note = "keep"
        name = (item.get("name") or "").lower()
        preview = (item.get("code_preview") or "").lower()
        if not item.get("active"):
            note = "inactive — review whether to delete"
        elif "one-shot" in name or "one-shot" in preview or "probe" in name:
            note = "FLAG: one-shot / probe — likely obsolete after it ran"
        elif "adsense" in name and item.get("id") != 7:
            note = "FLAG: extra AdSense-related snippet — confirm still needed"
        elif item.get("id") == 9:
            note = "FLAG: AdSense source probe — deactivate leftover"
        elif item.get("id") == 10:
            note = "FLAG: AdSense one-shot disable — already applied, can deactivate"
        flags.append(item | {"review": note})

    snip_rows = [
        [
            str(s["id"]),
            s.get("name") or "",
            "yes" if s.get("active") else "no",
            str(s.get("scope") or ""),
            str(s.get("priority") or ""),
            s.get("review") or "",
        ]
        for s in flags
    ]
    snip_md = [
        "# Code Snippets inventory",
        "",
        f"- Generated: {now}",
        "- Nothing was deleted. Items marked FLAG need confirmation before deactivate/delete.",
        "",
        md_table(["ID", "Name", "Active", "Scope", "Priority", "Review"], snip_rows),
        "",
        "Active keepers if still doing their job:",
        "- Rank Math REST / meta (snippet 5)",
        "- Schema JSON-LD (snippet 6)",
        "- Single AdSense loader (snippet 7)",
        "- Homepage chrome / sticky header (snippet 8)",
        "- Mobile performance (snippet 11)",
        "",
    ]
    (ROOT / "audit" / "code-snippets-inventory.md").write_text("\n".join(snip_md), encoding="utf-8")

    cons_rows = []
    for row in consistency:
        footer = row.get("footer") or {}
        missing = [k for k, v in footer.items() if not v]
        cons_rows.append(
            [
                str(row.get("id", "")),
                row.get("page", ""),
                str(row.get("http", "")),
                "yes" if row.get("footer_ok") else "missing: " + ", ".join(missing),
                "yes" if row.get("sticky_header_css") else "no",
                "yes" if row.get("header_present") else "no",
            ]
        )
    cons_md = [
        "# Sitewide consistency",
        "",
        f"- Generated: {now}",
        "- Footer is the Twenty Twenty-Five template part (wp_id 295): About Us, Contact, Privacy, Terms, © 2026.",
        "- Sticky header comes from Code Snippet 8 (`header.wp-block-template-part { position: sticky }`).",
        "- Books in the primary nav points at the homepage featured section (`/#eb-featured`), not a separate page.",
        "",
        md_table(["Page ID", "Page", "HTTP", "Footer links", "Sticky CSS", "Header"], cons_rows),
        "",
    ]
    problems = []
    for row in consistency:
        if row.get("http") != 200:
            problems.append(f"- {row['page']} HTTP {row.get('http')}")
        if not row.get("footer_ok"):
            problems.append(f"- {row['page']} footer incomplete: {row.get('footer')}")
        if not row.get("sticky_header_css"):
            problems.append(f"- {row['page']} sticky header CSS not found in HTML.")
        if not row.get("header_present"):
            problems.append(f"- {row['page']} theme header markup missing.")
    if problems:
        cons_md.append("Inconsistencies:")
        cons_md.extend(problems)
    else:
        cons_md.append("No inconsistencies found on Home, About Us, About the Author, HIRED FOR RESULTS, Construction CPM, or Contact.")
    cons_md.append("")
    (ROOT / "audit" / "sitewide-consistency.md").write_text("\n".join(cons_md), encoding="utf-8")

    ads_ok = health["adsense_loader_count"] == 1 and not health["amp_auto_ads"]
    can_ok = health["canonical"] in ("https://engenderbooks.com/", "https://engenderbooks.com")
    schema_ok = any("Organization" in str(t) or "WebSite" in str(t) for t in health["schema_types"])
    health_md = [
        "# Site health (final)",
        "",
        f"- Timestamp: {health['fetched']}",
        f"- URL: https://engenderbooks.com/",
        f"- HTTP: {health['http']}",
        f"- HTML bytes: {health['html_bytes']}",
        "",
        "## Checks",
        "",
        md_table(
            ["Check", "Result", "Detail"],
            [
                ["HTTP 200", "pass" if health["http"] == 200 else "fail", str(health["http"])],
                ["AdSense loader count", "pass" if ads_ok else "fail", str(health["adsense_loader_count"])],
                ["AMP auto-ads absent", "pass" if not health["amp_auto_ads"] else "fail", str(health["amp_auto_ads"])],
                ["Meta description", "pass" if health["has_meta_description"] else "fail", health["meta_description"][:160]],
                ["OG description", "pass" if health["has_og_description"] else "fail", "present" if health["has_og_description"] else "missing"],
                ["Canonical", "pass" if can_ok else "fail", health["canonical"]],
                ["Viewport", "pass" if health["viewport"] else "fail", "present" if health["viewport"] else "missing"],
                ["Charset", "pass" if health["charset"] else "fail", "present" if health["charset"] else "missing"],
                ["JSON-LD", "pass" if schema_ok else "fail", ", ".join(str(t) for t in health["schema_types"]) or "none"],
            ],
        ),
        "",
        "Homepage is page ID 8. AdSense is Code Snippet 7. Schema is Code Snippet 6.",
        "",
    ]
    (ROOT / "audit" / "site-health-final.md").write_text("\n".join(health_md), encoding="utf-8")


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "errors": []}
    try:
        images = audit_images()
        snippets = inventory_snippets()
        consistency = check_consistency()
        health = site_health()
        write_reports(images, snippets, consistency, health)
        report["images"] = {
            "checked": len(images["images"]),
            "fixed": sum(1 for r in images["images"] if r["action"] == "fixed"),
            "correct": sum(1 for r in images["images"] if r["status"] in ("correct", "correct_display_thumb", "kept_display_size")),
            "updates": images["updates"],
        }
        report["snippets"] = [{"id": s["id"], "name": s["name"], "active": s["active"]} for s in snippets]
        report["consistency"] = [{"page": r["page"], "http": r.get("http"), "footer_ok": r.get("footer_ok"), "sticky": r.get("sticky_header_css")} for r in consistency]
        report["health"] = health
        report["ok"] = health.get("http") == 200
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc)})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
