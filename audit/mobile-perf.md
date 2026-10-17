# Mobile performance

- Deployed: 2026-10-17T05:14:53Z (snippet 11 updated again for `wp-fonts-local` swap + Super Cache flush)
- Target: Lighthouse mobile 68 → 85+
- Live homepage HTTP: **200**
- Rollback page 8: `audit/history/20261017T051446Z-page-8-mobile-perf-predeploy.json`
- Restore: `python3 code/wp_agent.py restore --log audit/history/20261017T051446Z-page-8-mobile-perf-predeploy.json --yes`
- Deactivate Code Snippet **11** (“EngenderBooks mobile performance”) to roll back script/CSS behavior

## What changed

### 1. Unused JavaScript (homepage)

Code Snippet 11 (front-end, priority 1) dequeues on the front page / page ID 8:

| Handle | Why |
| --- | --- |
| `contact-form-7`, `swv`, `wpcf7-recaptcha` + CF7 CSS | No form on the homepage |
| `wpforms`, `wpforms-modern`, `wpforms-lite` + WPForms CSS | No WPForms embed on the homepage |
| `jquery`, `jquery-core`, `jquery-migrate` | Only CF7 needed them on this page |
| `googlesitekit-events-provider-contact-form-7` | No CF7 to track |
| `googlesitekit-events-provider-wpforms` | No WPForms to track |
| `wordfence-ls` | Defensive; Wordfence is **not installed** |

jQuery Migrate is also deregistered site-wide. Plugin files were not edited.

### 2. Image width / height (page ID 8)

Updated via REST from `code/content/home-modern.html`:

| Image | width | height |
| --- | --- | --- |
| `16.webp` (HIRED FOR RESULTS) | 656 | 813 |
| `cover-page-original.png` (Construction CPM) | 497 | 703 |
| `author-photo.webp` | 792 | 533 |

Header/footer logos already had dimensions (512×512 and 47×47).

### 3. Font-display: swap

- `wp_get_global_stylesheet` replaces `font-display:fallback` → `swap`
- Extra `@font-face` for Platypi and Ysabeau Office (normal + italic)
- Output buffer rewrites leftover `wp-fonts-local` faces so Lighthouse sees swap only

### 4. Render-blocking CSS

Twenty Twenty-Five `style.css` is rewritten to `media="print" onload="this.media='all'"` on the homepage. CF7 CSS is dequeued there, so it is no longer render-blocking.

## Live homepage after change

**Head scripts (both async):** AdSense `adsbygoogle.js`, Site Kit `gtag/js?id=GT-MRQFTVDP`

**Footer scripts kept (needed):** block navigation view, WPConsent banner, Site Kit consent-mode, Site Kit content-events, WP Consent API

**Removed from homepage:** jQuery 3.7.1, jQuery Migrate 3.4.1, CF7 `swv` + `index.js` + `styles.css`, Site Kit CF7/WPForms event providers

**Head CSS:** only deferred `twentytwentyfive/style.css`

**Fonts:** 0× `font-display:fallback`, 8× `font-display:swap`

## Plugins / snippets touched

- **Created/updated:** Code Snippet 11 — EngenderBooks mobile performance (active)
- **Page 8 content:** width/height attributes only
- **Not modified:** Site Kit, CF7, WPForms, WPConsent, theme PHP
- **Not present:** Wordfence frontend

WP Super Cache was flushed once (`eb_perf_cache_cleared_v2`) so `/` is not serving a stale HTML snapshot.
