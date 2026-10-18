# EngenderBooks Redesign

Tracking audit, redesign, SEO, and performance for [engenderbooks.com](https://engenderbooks.com/). Live writes go through the WordPress REST bridge. This repo is not a Vercel app.

## Current live state

- **Theme:** Twenty Twenty-Five (block theme). Homepage template: page-no-title.
- **Homepage:** page ID 8 — modern landing (navy / cream / gold).
- **Key pages:** About Us `941`, About the Author `99`, HIRED FOR RESULTS `80`, Construction CPM `773`, Contact `12`, Privacy `3`, Terms `940`, Table of Contents `255`.
- **Code Snippets (active):** 5 Rank Math meta, 6 Schema JSON-LD, 7 single AdSense loader, 8 sticky header + top ad gap, 11 mobile performance.
- **AdSense:** one async `ca-pub-8969871609043269` tag in `<head>`.
- **Latest audits:** `audit/site-health-final.md`, `audit/image-dimension-audit.md`, `audit/code-snippets-inventory.md`, `audit/sitewide-consistency.md`, `audit/mobile-perf.md`.

## WordPress REST bridge

Copy `.env.example` to `.env` and set `WP_USERNAME` plus a WordPress Application Password. `.env` is gitignored.

```bash
python3 code/wp_agent.py test
python3 code/wp_agent.py pages
python3 code/wp_agent.py menus
python3 code/wp_agent.py update --id 8 --content-file code/content/home-modern.html --yes
python3 code/wp_agent.py restore --log audit/history/<file>.json --yes
```

Apply scripts (each snapshots before writing):

```bash
python3 code/apply_site_updates.py
python3 code/apply_seo_and_nav.py
python3 code/apply_schema_and_home.py
python3 code/apply_footer_books_ads.py
python3 code/apply_homepage_modern.py
python3 code/apply_homepage_layout_fixes.py
python3 code/apply_adsense_dedup.py
python3 code/apply_mobile_perf.py
python3 code/apply_batch_audit.py
python3 code/apply_menu_hierarchy.py
python3 code/apply_post_book_cta.py
python3 code/apply_post_seo.py
python3 code/apply_about_us.py
```

Homepage rollback:

```bash
python3 code/wp_agent.py restore --log audit/history/20261017T002200Z-page-8-homepage-modern-predeploy.json --yes
```

History JSON under `audit/history/` is gitignored.

## Design mockup

Local wireframe only (does not change WordPress):

```bash
python3 -m http.server 43217 --bind 127.0.0.1 --directory design
```

Then open `http://127.0.0.1:43217/homepage-modern.html`.
