#!/usr/bin/env python3
"""WordPress REST API bridge for EngenderBooks site updates.

Reads WP_SITE_URL, WP_USERNAME, and WP_APP_PASSWORD from the environment
or a local .env file. Page updates write a rollback snapshot to
audit/history/ before any write is sent.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = ROOT / ".env"
HISTORY_DIR = ROOT / "audit" / "history"
USER_AGENT = "EngenderBooksWPAgent/1.0"
TIMEOUT_SECONDS = 30
PAGE_FIELDS = ("id", "date", "modified", "slug", "status", "type", "link", "title", "content", "excerpt", "parent", "template", "menu_order", "meta")


class WPAgentError(Exception):
    """Raised when a REST call or local safety check fails."""

    def __init__(self, message: str, *, status: int | None = None, payload: Any = None):
        super().__init__(message)
        self.status = status
        self.payload = payload


def load_env_file(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE lines. Does not override variables already in os.environ."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        values[key] = value
        if key not in os.environ:
            os.environ[key] = value
    return values


def env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None or not str(value).strip():
        raise WPAgentError(f"Missing required environment variable: {name}")
    return str(value).strip()


def site_base() -> str:
    return env("WP_SITE_URL").rstrip("/")


def rest_root() -> str:
    return f"{site_base()}/wp-json/wp/v2"


def basic_auth_header() -> str:
    username = env("WP_USERNAME")
    password = env("WP_APP_PASSWORD").replace(" ", "")
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    return f"Basic {token}"


def json_dumps(data: Any) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False, default=str)


def emit(data: Any) -> None:
    sys.stdout.write(json_dumps(data) + "\n")


def request(
    method: str,
    url: str,
    *,
    body: dict[str, Any] | None = None,
    auth: bool = True,
    query: dict[str, Any] | None = None,
) -> Any:
    if query:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(query, doseq=True)

    headers = {
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if auth:
        headers["Authorization"] = basic_auth_header()

    req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
    context = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS, context=context) as response:
            raw = response.read()
            if not raw:
                return None
            try:
                return json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError as exc:
                raise WPAgentError(f"Response from {url} was not valid JSON: {exc}") from exc
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        parsed: Any = detail
        try:
            parsed = json.loads(detail) if detail else None
        except json.JSONDecodeError:
            parsed = detail.strip() or None
        message = _http_error_message(exc.code, url, parsed)
        raise WPAgentError(message, status=exc.code, payload=parsed) from exc
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        raise WPAgentError(f"Could not reach {url}: {reason}") from exc
    except TimeoutError as exc:
        raise WPAgentError(f"Timed out after {TIMEOUT_SECONDS}s calling {url}") from exc


def _http_error_message(status: int, url: str, payload: Any) -> str:
    wp_message = None
    if isinstance(payload, dict):
        wp_message = payload.get("message") or payload.get("code")
    if status in (401, 403):
        hint = "Check WP_USERNAME and WP_APP_PASSWORD (Application Password, not the login password)."
        extra = f" WordPress said: {wp_message}" if wp_message else ""
        return f"Authentication failed ({status}) for {url}.{extra} {hint}"
    if status == 404:
        return f"Not found (404): {url}"
    if wp_message:
        return f"WordPress REST error {status} for {url}: {wp_message}"
    return f"HTTP {status} from {url}"


def rendered(field: Any) -> Any:
    if isinstance(field, dict) and "rendered" in field:
        return field.get("rendered")
    return field


def summarize_page(page: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": page.get("id"),
        "slug": page.get("slug"),
        "status": page.get("status"),
        "title": rendered(page.get("title")),
        "link": page.get("link"),
        "modified": page.get("modified"),
        "template": page.get("template"),
        "parent": page.get("parent"),
    }


def snapshot_page(page: dict[str, Any]) -> dict[str, Any]:
    snap = {key: page.get(key) for key in PAGE_FIELDS if key in page}
    snap["title_raw"] = page.get("title")
    snap["content_raw"] = page.get("content")
    snap["excerpt_raw"] = page.get("excerpt")
    return snap


def test_connection() -> dict[str, Any]:
    """GET /wp-json/wp/v2/ and report whether auth is accepted."""
    index_url = f"{rest_root()}/"
    public = request("GET", index_url, auth=False)
    result: dict[str, Any] = {
        "ok": False,
        "site": site_base(),
        "rest_root": rest_root(),
        "public_ok": True,
        "namespace": None,
        "authenticated": False,
        "routes_sample": [],
    }
    if isinstance(public, dict):
        result["namespace"] = public.get("namespace") or public.get("name")
        routes = public.get("routes") or {}
        if isinstance(routes, dict):
            result["routes_sample"] = sorted(routes.keys())[:12]
    elif isinstance(public, list):
        result["routes_sample"] = [f"collection:{len(public)}"]
    try:
        me = request("GET", f"{site_base()}/wp-json/wp/v2/users/me", query={"context": "edit"})
        result["authenticated"] = True
        result["ok"] = True
        if isinstance(me, dict):
            result["user"] = {
                "id": me.get("id"),
                "name": me.get("name"),
                "slug": me.get("slug"),
                "roles": me.get("roles"),
            }
    except WPAgentError as exc:
        result["authenticated"] = False
        result["ok"] = False
        result["auth_error"] = str(exc)
        result["auth_status"] = exc.status
    return result


def fetch_pages(*, status: str = "any", per_page: int = 100) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    page_num = 1
    context = "edit"
    current_status = status
    while True:
        query: dict[str, Any] = {
            "per_page": min(per_page, 100),
            "page": page_num,
            "context": context,
            "_fields": "id,date,modified,slug,status,type,link,title,parent,template,menu_order",
        }
        if current_status:
            query["status"] = current_status
        try:
            batch = request("GET", f"{rest_root()}/pages", query=query)
        except WPAgentError as exc:
            # Logged-out REST rejects status=any and context=edit.
            if exc.status in (400, 401, 403) and page_num == 1 and (current_status == "any" or context == "edit"):
                current_status = "publish" if current_status == "any" else current_status
                context = "view"
                continue
            raise
        if not isinstance(batch, list) or not batch:
            break
        pages.extend(summarize_page(item) for item in batch if isinstance(item, dict))
        if len(batch) < min(per_page, 100):
            break
        page_num += 1
        if page_num > 50:
            break
    return pages


def fetch_page(page_id: int, *, context: str = "edit") -> dict[str, Any]:
    page = request(
        "GET",
        f"{rest_root()}/pages/{page_id}",
        query={"context": context},
    )
    if not isinstance(page, dict):
        raise WPAgentError(f"Unexpected response fetching page {page_id}")
    return page


def _try_endpoint(path: str, query: dict[str, Any] | None = None, *, auth: bool = True) -> dict[str, Any]:
    url = f"{rest_root()}{path}"
    try:
        data = request("GET", url, query=query, auth=auth)
        return {"ok": True, "url": url, "auth": auth, "data": data}
    except WPAgentError as exc:
        if auth and exc.status in (401, 403):
            public_query = dict(query or {})
            if public_query.get("context") == "edit":
                public_query["context"] = "view"
            fallback = _try_endpoint(path, public_query, auth=False)
            if fallback.get("ok"):
                fallback["auth_fallback"] = "public"
                return fallback
        return {
            "ok": False,
            "url": url,
            "auth": auth,
            "status": exc.status,
            "error": str(exc),
            "payload": exc.payload if isinstance(exc.payload, dict) else None,
        }


def fetch_navigation() -> dict[str, Any]:
    """Block-theme navigation posts, classic menus, and menu items."""
    endpoints = [
        ("/navigation", {"per_page": 100, "context": "edit"}),
        ("/menus", {"per_page": 100, "context": "edit"}),
        ("/menu-items", {"per_page": 100, "context": "edit"}),
    ]
    collected: dict[str, Any] = {"ok": False, "site": site_base(), "endpoints": {}}
    for path, query in endpoints:
        key = path.strip("/")
        collected["endpoints"][key] = _try_endpoint(path, query)

    nav = collected["endpoints"].get("navigation", {})
    menus = collected["endpoints"].get("menus", {})
    items = collected["endpoints"].get("menu-items", {})
    collected["ok"] = any(block.get("ok") for block in collected["endpoints"].values())

    summaries: list[dict[str, Any]] = []
    if nav.get("ok") and isinstance(nav.get("data"), list):
        for entry in nav["data"]:
            if not isinstance(entry, dict):
                continue
            summaries.append(
                {
                    "source": "navigation",
                    "id": entry.get("id"),
                    "status": entry.get("status"),
                    "slug": entry.get("slug"),
                    "title": rendered(entry.get("title")),
                }
            )
    if menus.get("ok") and isinstance(menus.get("data"), list):
        for entry in menus["data"]:
            if not isinstance(entry, dict):
                continue
            summaries.append(
                {
                    "source": "menus",
                    "id": entry.get("id"),
                    "slug": entry.get("slug"),
                    "name": entry.get("name") or rendered(entry.get("title")),
                }
            )
    if items.get("ok") and isinstance(items.get("data"), list):
        collected["menu_items"] = [
            {
                "id": entry.get("id"),
                "title": rendered(entry.get("title")),
                "status": entry.get("status"),
                "url": entry.get("url"),
                "type": entry.get("type"),
                "parent": entry.get("parent"),
                "menus": entry.get("menus"),
            }
            for entry in items["data"]
            if isinstance(entry, dict)
        ]
    collected["summaries"] = summaries
    return collected


def history_path(page_id: int, action: str) -> Path:
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return HISTORY_DIR / f"{stamp}-page-{page_id}-{action}.json"


def write_history(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json_dumps(payload) + "\n", encoding="utf-8")
    return path


def update_page(
    page_id: int,
    *,
    title: str | None = None,
    content: str | None = None,
    excerpt: str | None = None,
    slug: str | None = None,
    status: str | None = None,
    meta: dict[str, Any] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if not any([title, content, excerpt, slug, status, meta]):
        raise WPAgentError("Nothing to update. Pass --title, --content, --excerpt, --slug, --status, and/or --meta.")

    before = fetch_page(page_id)
    changes: dict[str, Any] = {}
    if title is not None:
        changes["title"] = title
    if content is not None:
        changes["content"] = content
    if excerpt is not None:
        changes["excerpt"] = excerpt
    if slug is not None:
        changes["slug"] = slug
    if status is not None:
        changes["status"] = status
    if meta is not None:
        changes["meta"] = meta

    log = {
        "action": "update_page",
        "page_id": page_id,
        "site": site_base(),
        "dry_run": dry_run,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "before": snapshot_page(before),
        "requested": changes,
        "after": None,
        "status": "dry_run" if dry_run else "pending",
        "error": None,
    }
    log_path = history_path(page_id, "dry-run" if dry_run else "update")
    write_history(log_path, log)
    log["history_file"] = str(log_path.relative_to(ROOT))

    if dry_run:
        log["ok"] = True
        log["message"] = "Dry run only. Rollback snapshot written; no write was sent to WordPress."
        write_history(log_path, log)
        return log

    try:
        after = request("POST", f"{rest_root()}/pages/{page_id}", body=changes)
        if not isinstance(after, dict):
            raise WPAgentError("WordPress returned a non-object response after update.")
        log["after"] = snapshot_page(after)
        log["status"] = "updated"
        log["ok"] = True
        write_history(log_path, log)
        return log
    except WPAgentError as exc:
        log["status"] = "failed"
        log["ok"] = False
        log["error"] = str(exc)
        log["error_status"] = exc.status
        write_history(log_path, log)
        raise WPAgentError(
            f"{exc} Rollback snapshot is at {log['history_file']}. "
            f"Restore with: python code/wp_agent.py restore --log {log['history_file']}"
        ) from exc


def create_page(
    *,
    title: str,
    content: str,
    excerpt: str | None = None,
    slug: str | None = None,
    status: str = "publish",
    parent: int | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "title": title,
        "content": content,
        "status": status,
    }
    if excerpt is not None:
        body["excerpt"] = excerpt
    if slug:
        body["slug"] = slug
    if parent is not None:
        body["parent"] = parent

    log = {
        "action": "create_page",
        "page_id": None,
        "site": site_base(),
        "dry_run": dry_run,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "before": None,
        "requested": body,
        "after": None,
        "status": "dry_run" if dry_run else "pending",
        "error": None,
    }
    log_path = history_path(0, "create-dry-run" if dry_run else "create")
    write_history(log_path, log)
    log["history_file"] = str(log_path.relative_to(ROOT))

    if dry_run:
        log["ok"] = True
        log["message"] = "Dry run only. Create payload written; no write was sent to WordPress."
        write_history(log_path, log)
        return log

    try:
        after = request("POST", f"{rest_root()}/pages", body=body)
        if not isinstance(after, dict) or not after.get("id"):
            raise WPAgentError("WordPress returned an unexpected response after create.")
        log["page_id"] = after.get("id")
        log["after"] = snapshot_page(after)
        log["link"] = after.get("link")
        log["status"] = "created"
        log["ok"] = True
        final_path = history_path(int(after["id"]), "create")
        log["history_file"] = str(final_path.relative_to(ROOT))
        write_history(final_path, log)
        if log_path != final_path and log_path.exists():
            log_path.unlink()
        return log
    except WPAgentError as exc:
        log["status"] = "failed"
        log["ok"] = False
        log["error"] = str(exc)
        log["error_status"] = exc.status
        write_history(log_path, log)
        raise WPAgentError(f"{exc} Create payload snapshot is at {log['history_file']}.") from exc


def update_settings(
    *,
    title: str | None = None,
    description: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if title is None and description is None:
        raise WPAgentError("Nothing to update. Pass --title and/or --description.")
    before = request("GET", f"{rest_root()}/settings")
    if not isinstance(before, dict):
        raise WPAgentError("Unexpected settings response from WordPress.")
    changes: dict[str, Any] = {}
    if title is not None:
        changes["title"] = title
    if description is not None:
        changes["description"] = description
    log = {
        "action": "update_settings",
        "page_id": 0,
        "site": site_base(),
        "dry_run": dry_run,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "before": {"title": before.get("title"), "description": before.get("description")},
        "requested": changes,
        "after": None,
        "status": "dry_run" if dry_run else "pending",
        "error": None,
    }
    log_path = history_path(0, "settings-dry-run" if dry_run else "settings")
    write_history(log_path, log)
    log["history_file"] = str(log_path.relative_to(ROOT))
    if dry_run:
        log["ok"] = True
        log["message"] = "Dry run only. Settings snapshot written; no write was sent to WordPress."
        write_history(log_path, log)
        return log
    try:
        after = request("POST", f"{rest_root()}/settings", body=changes)
        if not isinstance(after, dict):
            raise WPAgentError("WordPress returned an unexpected settings response.")
        log["after"] = {"title": after.get("title"), "description": after.get("description")}
        log["status"] = "updated"
        log["ok"] = True
        write_history(log_path, log)
        return log
    except WPAgentError as exc:
        log["status"] = "failed"
        log["ok"] = False
        log["error"] = str(exc)
        write_history(log_path, log)
        raise WPAgentError(
            f"{exc} Settings snapshot is at {log['history_file']}."
        ) from exc


def find_page_by_slug(slug: str) -> dict[str, Any] | None:
    batch = request(
        "GET",
        f"{rest_root()}/pages",
        query={"slug": slug, "per_page": 10, "context": "edit", "status": "any"},
    )
    if isinstance(batch, list) and batch and isinstance(batch[0], dict):
        return batch[0]
    public = request(
        "GET",
        f"{rest_root()}/pages",
        query={"slug": slug, "per_page": 10, "context": "view"},
        auth=False,
    )
    if isinstance(public, list) and public and isinstance(public[0], dict):
        return public[0]
    return None


def restore_page(log_file: Path) -> dict[str, Any]:
    path = log_file if log_file.is_absolute() else ROOT / log_file
    if not path.is_file():
        raise WPAgentError(f"History file not found: {path}")
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise WPAgentError(f"History file is not valid JSON: {path}") from exc

    page_id = record.get("page_id")
    before = record.get("before") or {}
    if not page_id:
        raise WPAgentError("History file is missing page_id.")

    restore_body: dict[str, Any] = {}
    title = before.get("title_raw") or before.get("title")
    content = before.get("content_raw") or before.get("content")
    excerpt = before.get("excerpt_raw") or before.get("excerpt")
    if isinstance(title, dict):
        restore_body["title"] = title.get("raw") or title.get("rendered")
    elif title:
        restore_body["title"] = title
    if isinstance(content, dict):
        restore_body["content"] = content.get("raw") or content.get("rendered")
    elif content:
        restore_body["content"] = content
    if isinstance(excerpt, dict) and excerpt.get("raw") is not None:
        restore_body["excerpt"] = excerpt.get("raw")
    if before.get("slug"):
        restore_body["slug"] = before.get("slug")
    if before.get("status"):
        restore_body["status"] = before.get("status")
    if before.get("meta"):
        restore_body["meta"] = before.get("meta")
    if not restore_body:
        raise WPAgentError("History file has no restorable title/content/meta.")

    current = fetch_page(int(page_id))
    restore_log = {
        "action": "restore_page",
        "page_id": page_id,
        "site": site_base(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_history": str(path.relative_to(ROOT)) if ROOT in path.parents or path.parent == ROOT else str(path),
        "before": snapshot_page(current),
        "requested": restore_body,
        "after": None,
        "status": "pending",
        "error": None,
    }
    restore_path = history_path(int(page_id), "restore")
    write_history(restore_path, restore_log)

    try:
        after = request("POST", f"{rest_root()}/pages/{page_id}", body=restore_body)
        if not isinstance(after, dict):
            raise WPAgentError("WordPress returned a non-object response after restore.")
        restore_log["after"] = snapshot_page(after)
        restore_log["status"] = "restored"
        restore_log["ok"] = True
        restore_log["history_file"] = str(restore_path.relative_to(ROOT))
        write_history(restore_path, restore_log)
        return restore_log
    except WPAgentError as exc:
        restore_log["status"] = "failed"
        restore_log["ok"] = False
        restore_log["error"] = str(exc)
        write_history(restore_path, restore_log)
        raise


def parse_meta(raw: str | None) -> dict[str, Any] | None:
    if raw is None:
        return None
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise WPAgentError("--meta must be valid JSON object text.") from exc
    if not isinstance(value, dict):
        raise WPAgentError("--meta must be a JSON object.")
    return value


def read_content_arg(content: str | None, content_file: str | None) -> str | None:
    if content is not None and content_file:
        raise WPAgentError("Pass only one of --content or --content-file.")
    if content_file:
        path = Path(content_file)
        if not path.is_file():
            raise WPAgentError(f"Content file not found: {path}")
        return path.read_text(encoding="utf-8")
    return content


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="WordPress REST API bridge for EngenderBooks.",
    )
    parser.add_argument(
        "--env-file",
        default=str(DEFAULT_ENV_FILE),
        help="Path to .env (default: repo-root .env). Existing env vars win.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("test", help="Test REST index and authentication.")
    pages = sub.add_parser("pages", help="List pages (id, title, status, slug).")
    pages.add_argument("--status", default="any", help="WordPress status filter (default: any).")

    page = sub.add_parser("page", help="Fetch one page by ID.")
    page.add_argument("--id", type=int, required=True)

    sub.add_parser("menus", help="Fetch navigation / menus / menu-items.")

    update = sub.add_parser("update", help="Update a page. Writes a rollback JSON log first.")
    update.add_argument("--id", type=int, required=True)
    update.add_argument("--title")
    update.add_argument("--content", help="Raw HTML or block markup for post_content.")
    update.add_argument("--content-file", help="Read content from a file.")
    update.add_argument("--excerpt")
    update.add_argument("--slug")
    update.add_argument("--status")
    update.add_argument("--meta", help='JSON object, e.g. \'{"_custom":"value"}\'')
    update.add_argument(
        "--dry-run",
        action="store_true",
        help="Snapshot current page to audit/history/ without sending a write.",
    )
    update.add_argument(
        "--yes",
        action="store_true",
        help="Required for a live write (skipped for --dry-run).",
    )

    restore = sub.add_parser("restore", help="Restore a page from an audit/history JSON log.")
    restore.add_argument("--log", required=True, help="Path to a rollback JSON file.")
    restore.add_argument("--yes", action="store_true", required=True, help="Confirm live restore.")

    create = sub.add_parser("create", help="Create a page. Writes a JSON log of the payload.")
    create.add_argument("--title", required=True)
    create.add_argument("--content", help="Raw HTML or block markup.")
    create.add_argument("--content-file", help="Read content from a file.")
    create.add_argument("--excerpt")
    create.add_argument("--slug")
    create.add_argument("--status", default="publish")
    create.add_argument("--parent", type=int)
    create.add_argument("--dry-run", action="store_true")
    create.add_argument("--yes", action="store_true", help="Required for a live create.")

    settings = sub.add_parser("settings", help="Update site title and tagline (Settings).")
    settings.add_argument("--title")
    settings.add_argument("--description")
    settings.add_argument("--dry-run", action="store_true")
    settings.add_argument("--yes", action="store_true")
    return parser


def fail(message: str, *, status: int | None = None) -> int:
    error: dict[str, Any] = {"ok": False, "error": message}
    if status is not None:
        error["status"] = status
    sys.stderr.write(json_dumps(error) + "\n")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    load_env_file(Path(args.env_file))

    try:
        if args.command == "test":
            result = test_connection()
            emit(result)
            return 0 if result.get("ok") else 1
        if args.command == "pages":
            pages = fetch_pages(status=args.status)
            emit({"ok": True, "count": len(pages), "pages": pages})
            return 0
        if args.command == "page":
            emit(summarize_page(fetch_page(args.id)))
            return 0
        if args.command == "menus":
            result = fetch_navigation()
            emit(result)
            return 0 if result.get("ok") else 1
        if args.command == "update":
            content = read_content_arg(args.content, args.content_file)
            if not args.dry_run and not args.yes:
                raise WPAgentError("Refusing live update without --yes. Use --dry-run to snapshot only.")
            result = update_page(
                args.id,
                title=args.title,
                content=content,
                excerpt=args.excerpt,
                slug=args.slug,
                status=args.status,
                meta=parse_meta(args.meta),
                dry_run=args.dry_run,
            )
            emit(result)
            return 0 if result.get("ok") else 1
        if args.command == "restore":
            emit(restore_page(Path(args.log)))
            return 0
        if args.command == "create":
            content = read_content_arg(args.content, args.content_file)
            if not content:
                raise WPAgentError("Create requires --content or --content-file.")
            if not args.dry_run and not args.yes:
                raise WPAgentError("Refusing live create without --yes. Use --dry-run to snapshot only.")
            result = create_page(
                title=args.title,
                content=content,
                excerpt=args.excerpt,
                slug=args.slug,
                status=args.status,
                parent=args.parent,
                dry_run=args.dry_run,
            )
            emit(result)
            return 0 if result.get("ok") else 1
        if args.command == "settings":
            if not args.dry_run and not args.yes:
                raise WPAgentError("Refusing live settings update without --yes.")
            result = update_settings(
                title=args.title,
                description=args.description,
                dry_run=args.dry_run,
            )
            emit(result)
            return 0 if result.get("ok") else 1
        parser.error(f"Unknown command: {args.command}")
    except WPAgentError as exc:
        return fail(str(exc), status=exc.status)
    except KeyboardInterrupt:
        return fail("Interrupted.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
