#!/usr/bin/env python3
"""Set Rank Math title, description, and focus keyword on three blog posts."""

from __future__ import annotations

import sys
import time
from datetime import datetime, timezone
from pathlib import Path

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

TARGETS = [
    {
        "slug": "the-critical-path-your-schedules-red-line",
        "rank_math_focus_keyword": "critical path method construction",
        "rank_math_title": "The Critical Path Method in Construction | EngenderBooks",
        "rank_math_description": (
            "Learn how the Critical Path Method (CPM) acts as your schedule's red line. "
            "Master float, early/late dates, and project control for engineering projects."
        ),
    },
    {
        "slug": "a-list-of-tasks-is-not-a-schedule",
        "rank_math_focus_keyword": "construction schedule logic",
        "rank_math_title": "Construction Schedule Logic & Relationships Explained | EngenderBooks",
        "rank_math_description": (
            "Discover why a list of tasks isn't a schedule. Learn how FS, SS, FF "
            "relationships and lags build realistic construction project logic."
        ),
    },
    {
        "slug": "controlling-the-timeline-from-schedule-updates-to-project-decisions",
        "rank_math_focus_keyword": "cpm schedule update process",
        "rank_math_title": "CPM Schedule Update & Timeline Control Guide | EngenderBooks",
        "rank_math_description": (
            "Master the CPM schedule update cycle. Learn how to record actuals, "
            "analyze float variance, and protect construction milestones effectively."
        ),
    },
]
META_KEYS = ("rank_math_title", "rank_math_description", "rank_math_focus_keyword")
NOTE = ROOT / "audit" / "post-seo.md"


def rest(method: str, url: str, *, body: dict | None = None, query: dict | None = None):
    last: WPAgentError | None = None
    for attempt in range(4):
        try:
            return request(method, url, body=body, query=query)
        except WPAgentError as exc:
            last = exc
            time.sleep(2 ** attempt)
    raise last


def find_post(slug: str) -> dict:
    batch = rest(
        "GET",
        f"{rest_root()}/posts",
        query={"slug": slug, "context": "edit", "status": "publish", "per_page": 1},
    )
    if not isinstance(batch, list) or not batch:
        raise WPAgentError(f"No published post with slug {slug}")
    return batch[0]


def snapshot(post: dict, slug: str) -> str:
    path = history_path(int(post["id"]), f"post-seo-pre-{slug[:40]}")
    write_history(
        path,
        {
            "action": "post_seo_preupdate",
            "post_id": post.get("id"),
            "slug": slug,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "before": {
                "id": post.get("id"),
                "slug": post.get("slug"),
                "link": post.get("link"),
                "title": post.get("title"),
                "meta": {k: (post.get("meta") or {}).get(k) for k in META_KEYS},
            },
        },
    )
    return str(path.relative_to(ROOT))


def update_meta(post_id: int, meta: dict[str, str]) -> dict:
    after = rest("POST", f"{rest_root()}/posts/{post_id}", body={"meta": meta})
    stored = (after.get("meta") or {}) if isinstance(after, dict) else {}
    return {
        "id": post_id,
        "stored": {k: stored.get(k) for k in meta},
        "ok": all(stored.get(k) == v for k, v in meta.items()),
    }


def refetch_meta(post_id: int) -> dict:
    post = rest("GET", f"{rest_root()}/posts/{post_id}", query={"context": "edit"})
    meta = post.get("meta") or {}
    return {k: meta.get(k) for k in META_KEYS}


def flush_cache() -> dict:
    try:
        return {"ok": True, "result": rest("POST", f"{site_base()}/wp-json/wp-super-cache/v1/cache", body={})}
    except WPAgentError as exc:
        return {"ok": False, "status": exc.status, "error": str(exc)}


def main() -> int:
    load_env_file(ROOT / ".env")
    report: dict = {"ok": False, "actions": [], "errors": [], "verified": []}
    try:
        for target in TARGETS:
            slug = target["slug"]
            meta = {k: target[k] for k in META_KEYS}
            post = find_post(slug)
            snap = snapshot(post, slug)
            result = update_meta(int(post["id"]), meta)
            verified = refetch_meta(int(post["id"]))
            ok = all(verified.get(k) == meta[k] for k in META_KEYS)
            row = {
                "slug": slug,
                "id": post.get("id"),
                "link": post.get("link"),
                "snapshot": snap,
                "update_ok": result.get("ok"),
                "verified": verified,
                "ok": ok,
            }
            report["actions"].append(row)
            report["verified"].append(row)
        cache = flush_cache()
        report["actions"].append({"target": "flush_super_cache", **cache})
        NOTE.write_text(
            "\n".join(
                [
                    "# Blog post Rank Math SEO",
                    "",
                    f"- Applied: {datetime.now(timezone.utc).isoformat()}",
                    f"- Super Cache: {cache}",
                    "",
                    *[
                        f"- `{row['slug']}` (ID {row['id']}): title/description/keyword "
                        f"{'verified' if row['ok'] else 'FAILED'}"
                        for row in report["verified"]
                    ],
                    "",
                ]
            ),
            encoding="utf-8",
        )
        report["ok"] = all(row.get("ok") for row in report["verified"])
        emit(report)
        return 0 if report["ok"] else 1
    except WPAgentError as exc:
        report["errors"].append({"status": exc.status, "error": str(exc)})
        emit(report)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
