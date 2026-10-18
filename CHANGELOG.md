## [Unreleased]

### 2026-10-18

- About Us (941) typography matches About the Author (plain theme headings/body). See `audit/about-us-update.md`.
- Rank Math title/description/keyword set on posts 698, 692, and 710. See `audit/post-seo.md`.
- Single blog posts append a HIRED FOR RESULTS CTA banner (Code Snippet 12). Pages are excluded. See `audit/post-book-cta.md`.
- Header `wp_navigation` 294 rebuilt with nested About / Books & Services / HFR / quizzes. Existing page URLs only. See `audit/menu-hierarchy.md`.
- WPForms restored sitewide: Code Snippet 11 no longer deregisters `jquery-migrate` on every page. Homepage-only dequeues unchanged. Page 125 slug set to `self-assessment-ch-8`. See `audit/wpforms-investigation.md`.

### 2026-10-17

- **Homepage deploy.** Live page ID 8 uses the modern landing from `design/homepage-modern.html` (navy `#1a2a44` / cream `#f8f4e9` / gold `#c9a961`). Rollback: `audit/history/20261017T002200Z-page-8-homepage-modern-predeploy.json`. See `audit/homepage-modern-deploy.md`.
- **Layout fixes.** Full-width responsive service cards, collapsed body-level AdSense gap above the header, sticky theme header. Rollback: `audit/history/20261017T022232Z-page-8-layout-fixes-predeploy.json`. See `audit/homepage-layout-fixes.md`.
- **AdSense dedup.** One `adsbygoogle.js?client=ca-pub-8969871609043269` loader in `<head>` (Code Snippet 7). IHAF header/body duplicates and Site Kit `useSnippet` disabled. See `audit/adsense-tag-dedup.md`.
- **Mobile performance.** Homepage dequeues unused CF7 / WPForms / jQuery / Site Kit form-event scripts; Platypi and Ysabeau `font-display:swap`; Twenty Twenty-Five `style.css` deferred. Code Snippet 11. See `audit/mobile-perf.md`.
- **Author photo.** Homepage portrait uses `width="792" height="533"` (approved display size; file is 1128×760, same ratio) plus `height: auto`.
- **Batch audit.** Image width/height checked on pages 8, 941, 99, 80, 773. Page 80 cover `17-300x243.webp` and author photo attributes set to file size. Code Snippets inventoried (none deleted). Footer + sticky header confirmed on Home, About, books, Contact. Final health report written. See `audit/image-dimension-audit.md`, `audit/code-snippets-inventory.md`, `audit/sitewide-consistency.md`, `audit/site-health-final.md`.
- **Earlier today.** Footer links + © 2026; HIRED FOR RESULTS (80) and Construction CPM (773) synopsis/objectives/chapters; Schema.org Organization + WebSite JSON-LD; Rank Math meta via snippet 5; Privacy / Terms / About pages; local wireframe at `design/homepage-modern.html`.

## [0.1.0]
- Repo initialized.
