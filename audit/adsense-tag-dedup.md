# AdSense tag deduplication

Live check: `https://engenderbooks.com/`  
Publisher ID: `ca-pub-8969871609043269`  
Diagnosed: 2026-10-17 via authenticated REST probe `eb-audit/v1/ads-sources` (Code Snippet 9, deactivated after use).

## Before (raw injectors)

Three independent `adsbygoogle.js?client=ca-pub-8969871609043269` loaders were configured. Code Snippet 7 already collapsed rendered `adsbygoogle.js` tags to one, but the sources still fired and a body-level ad unit still printed the publisher ID.

| # | Source | Location | What it injects |
|---|---|---|---|
| 1 | **WPCode Lite / Insert Headers and Footers** option `ihaf_insert_header` | Header (wp_head) | Async `adsbygoogle.js?client=ca-pub-8969871609043269`, plus AMP `amp-auto-ads-0.1.js`, plus Google site-verification meta |
| 2 | **WPCode Lite / Insert Headers and Footers** option `ihaf_insert_body` | Immediately after `<body>` (before skip-link / header) | AMP `<amp-auto-ads data-ad-client="ca-pub-…">`, a second `adsbygoogle.js?client=ca-pub-…` script, and the `<!-- display -->` auto ad unit (`data-ad-slot="7919056804"`) |
| 3 | **Site Kit by Google** module AdSense, `useSnippet: true` (`googlesitekit_adsense_settings`) | `wp_head` (`<!-- Google AdSense snippet added by Site Kit -->`) | Official Site Kit AdSense snippet / `adsbygoogle.js` for `ca-pub-8969871609043269` |

Rendered homepage (after Snippet 7 output buffering) still showed:

1. One cleaned `<script async src="…adsbygoogle.js?client=ca-pub-8969871609043269">` in `<head>` (kept first match).
2. Body `<ins class="adsbygoogle" data-ad-client="ca-pub-8969871609043269" data-ad-slot="7919056804">` from IHAF body (not a loader script, but a second publisher-ID instance).

## Keep

- **Code Snippets ID 7** — `EngenderBooks single AdSense script`
- Prints exactly one async loader in `<head>`:
  `<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-8969871609043269" crossorigin="anonymous"></script>`
- Continues to strip leftover `adsbygoogle.js` tags and AMP auto-ads if another plugin re-adds them.

## Disable / remove

| Source | Action |
|---|---|
| IHAF header | AdSense + AMP scripts removed. Google site-verification meta kept. Backup option `eb_backup_ihaf_insert_header`. |
| IHAF body | Cleared (AMP auto-ads, duplicate loader, display unit). Backup `eb_backup_ihaf_insert_body`. |
| Site Kit AdSense | `useSnippet` set to `false`. Module left connected. Backup `eb_backup_googlesitekit_adsense_settings`. |

## Rollback

- Snippet 7: `audit/history/20261017T041806Z-page-7-snippet-7-pre-adsense-dedup.json`
- IHAF / Site Kit option backups are stored in WordPress options (`eb_backup_*`).
- Probe snippet 9 is deactivated after the audit.

Restore IHAF/Site Kit by copying the `eb_backup_*` option values back, and restore snippet 7 from the history JSON if needed.

## After (verified HTTP 200)

| Check | Result |
|---|---|
| `adsbygoogle.js` script tags | **1** |
| In `<head>` | **yes** |
| `ca-pub-8969871609043269` in body | 0 |
| AMP auto-ads | absent |
| Display slot `7919056804` | absent |
| Site Kit `useSnippet` | `false` |
| Snippet 7 | active |

Single remaining tag:

`<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-8969871609043269" crossorigin="anonymous"></script>`
