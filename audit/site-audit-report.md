# EngenderBooks Site Audit Report

**Site:** https://engenderbooks.com/  
**Audited:** 14 October 2026  
**Scope:** Homepage plus supporting URLs (`robots.txt`, WordPress sitemaps, REST index, key inner pages)  
**Method:** Live HTML/source inspection, HTTP headers, asset HEAD requests, REST namespace discovery. Lab scores (Lighthouse / PageSpeed Insights) were not available in this environment.

Severity key: 🔴 Critical | 🟡 Warning | 🟢 Good

---

## Executive summary

EngenderBooks is a WordPress 7.1.3 publisher site on the **Twenty Twenty-Five** theme. The homepage sells *HIRED FOR RESULTS* (Saleh Omeir, PMP, PMI-RMP) with a secondary Construction CPM Scheduling title and a blog.

The crawl surface is healthy (HTTPS, canonical on most pages, `robots.txt` + core sitemap). Conversion and SEO fundamentals are not: there is **no meta description**, **no Open Graph / Twitter tags**, **no JSON-LD** (Book / Person / Organization), **two H1s**, leaked placeholder nav labels, and **Google AdSense is injected above the skip link**. The HTML document is ~131 KB uncompressed (~26 KB gzip) with duplicated third-party ad scripts and four local variable fonts (~442 KB combined).

Highest-leverage next steps: unique titles + meta descriptions, Book/Author schema, a single H1, strip AdSense from the sales path, defer unused plugins on the homepage, and replace placeholder navigation.

---

## Findings at a glance

Verified live on 14 October 2026 from `https://engenderbooks.com/` source, headers, `robots.txt`, WordPress sitemaps, and REST namespaces.

### 🔴 Critical

| Finding | Evidence |
| --- | --- |
| **AdSense injects above the header** | `adsbygoogle.js` is requested **three times**. An `<ins class="adsbygoogle">` display unit and `<amp-auto-ads>` sit in `<body>` **before** the skip link and the `<header>`. First paint is an ad, not the brand or book offer. |
| **Broken navigation labels** | Public menu includes **`FULL_TOC_PAGE`** (also the page `<title>` for `/hired-for-results/full_toc_page/`) and **`Home – HFR`**. These are unfinished CMS slugs/shorthand, not customer-facing labels. |
| **Missing meta description** | No `<meta name="description">` on the homepage or sampled inner pages (`/hired-for-results/`, `/contact/`, `/blog/`, `/construction-cpm-scheduling-book/`, free-chapter, TOC). |
| **Missing JSON-LD** | No `application/ld+json`, microdata, or RDFa. No `Book`, `Person`, `Organization`, `Product`, or `BreadcrumbList`. Also no Open Graph / Twitter Card tags. |
| **Dual form plugins** | **Contact Form 7 6.1.7** (CSS/JS on the homepage with **zero forms**) **and WPForms** (REST `wpforms/v1`, Site Kit events provider, inlined CSS targeting `.wpforms-form`). Two form stacks plus jQuery on pages that do not show a form. |
| **Duplicate H1s** | Header site title is an H1 (`EB → Engender Books`); hero book title is a second H1 (`HIRED FOR RESULTS`). |
| **Homepage title is not an offer** | `<title>` is `EB → Engender Books – EB -> Engender Books publisher` — site name twice, no book, audience, or outcome. |

### 🟡 Warnings

| Finding | Evidence |
| --- | --- |
| **~442 KB local fonts** | Four self-hosted WOFF2 files from Twenty Twenty-Five: Platypi 71 KB + italic 72 KB; Ysabeau Office 167 KB + italic 133 KB. Italics are likely unused. CSS also references **Roboto** without loading it. |
| **jQuery on pages without forms** | Homepage loads jQuery 3.7.1 (88 KB) + Migrate 3.4.1 (14 KB) in `<head>` only because Contact Form 7 is enqueued globally. No `<form>` on the homepage. |
| Unrendered Markdown in hero copy | Literal `**on time, on budget, and to spec.**` and `*HIRED FOR RESULTS*` in the HTML. |
| Competing visual systems | TT5 lime/purple header vs inlined navy hero CSS (`#0A192F` / `#215dad`). |
| Large scaled WebP as image `src` | `0000FrontBack-scaled.webp` is 132 KB / 2560w, displayed at 600px. Duplicate second cover `16.webp`. Logo PNG uses `fetchpriority="high"`. |
| Sparse footer / weak trust | Footer is tagline + “Back to top” + “Read to Lead”. No ISBN, price, retailer, reviews, or testimonials. |
| Sitemap noise | Duplicate `/hired-for-results/self-assessment/`; `/category/uncategorized/`; `/qsm_quiz/` URLs alongside pretty quiz pages. Blog index has no canonical. |
| Stack leakage | `X-Powered-By: PHP/8.1.33`; generator tags for WordPress 7.1.3 and Site Kit 1.189.0; All-in-One WP Migration REST `ai1wm/v1` public. |

### 🟢 Positives

| Finding | Evidence |
| --- | --- |
| **robots.txt** | Live at `/robots.txt`. Blocks `/wp-admin/`, allows `admin-ajax.php`, declares `Sitemap: https://engenderbooks.com/wp-sitemap.xml`. |
| **Viewport** | `<meta name="viewport" content="width=device-width, initial-scale=1" />`. `lang="en-US"`, UTF-8. Responsive overlay nav with Open/Close ARIA labels. |
| **Author credentials** | Homepage H3: “About the Author: **Saleh Omeir, PMP, PMI-RMP**” plus 20+ years claim and a professional portrait with alt text. |
| HTTPS + host canonicalization | HTTP → HTTPS 301; `www` → apex 301. Homepage `rel="canonical"` is `https://engenderbooks.com/`. |
| Core sitemap | `wp-sitemap.xml` 200; `/sitemap.xml` 301s to it. Posts, pages, quizzes, categories, tags listed. |
| Modern image format | Book covers and author photo served as WebP; meaningful `alt` text. |
| Gzip | HTML ~131 KB uncompressed → ~26 KB gzip. |
| Consent defaults | Site Kit consent mode defaults to **denied** for EEA/UK; WPConsent banner present. |
| Skip link | “Skip to content” is present (though ads currently render above it). |
| Clear offer once ads are passed | Hero states the book, audience (engineers), outcome, and two CTAs: **VIEW DETAILS AND ORDER** and **DOWNLOAD CHAPTER 1 FREE**. |

---

## 1. Technical SEO

### Page title

| Page | `<title>` |
| --- | --- |
| Home | `EB → Engender Books – EB -> Engender Books publisher` |
| Book | `HIRED FOR RESULTS – EB → Engender Books` |
| Contact | `Contact – EB → Engender Books` |
| Blog | `Blog – EB → Engender Books` |
| TOC | `FULL_TOC_PAGE – EB → Engender Books` |
| Construction | `Construction CPM Scheduling Book – EB → Engender Books` |

- 🔴 **Homepage title is duplicated site name + tagline**, not a keyword-rich offer. Search snippets will not mention the book, the audience (engineers), or the outcome.
- 🔴 **`FULL_TOC_PAGE` is indexed as a public title** (and as a nav label). This is a leftover slug/placeholder.
- 🟡 Inner titles are auto-pattern `{Page} – {Site name}`. Fine as a suffix, but several pages (`Blog`, `Contact`, `Free Chapter Download`) do not describe the query they should rank for.
- 🟡 Site name uses `EB → Engender Books` with an arrow character; tagline uses `EB ->` (ASCII). Inconsistent branding in SERPs.

### Meta description

- 🔴 **No `<meta name="description">` on homepage or sampled inner pages.** Search engines will auto-generate snippets from body copy (hero markdown artifacts, author bio, cookie banner).
- 🔴 **No Open Graph (`og:title`, `og:description`, `og:image`) or Twitter Card tags.** Social and chat unfurls will be generic or wrong; the book cover will not be the share image.

### H1–H3 structure (homepage)

| Level | Count | Text |
| --- | --- | --- |
| H1 | 2 | `EB → Engender Books` (site title in header); `HIRED FOR RESULTS` (hero) |
| H2 | 3 | `Practical Project Management for Engineers`; `Cookie Consent`; `Cookie Preferences` |
| H3 | 2 | `About the Author: Saleh Omeir, PMP, PMI-RMP`; `Test the Book Before You Buy!` |

- 🔴 **Two H1s on the homepage.** The first is the site title in the header (`h1.wp-block-site-title`). The commercial H1 is the book title. Theme CSS even hides a page H1 on some templates (`#wp--skip-link--target > div > h1 { display: none !important; }`), which is a workaround rather than a heading strategy.
- 🟡 Cookie banner injects **H2s into the document outline** (`Cookie Consent`, `Cookie Preferences`).
- 🟡 Hero subtitle is an H2 (`Practical Project Management for Engineers`) — reasonable — but the value proposition uses raw Markdown (`**on time, on budget, and to spec.**`) instead of HTML `<strong>`. Author bio also contains `*HIRED FOR RESULTS*` as literal asterisks. Crawlers and users see unrendered markup.
- 🟡 Construction landing page has an **empty H1** plus a second site-title H1; the real title is an H2 (`Construction CPM Scheduling: From Theory to Software`).
- 🟢 Section H3s on the homepage (author, free chapter) are descriptive and conversion-oriented.

### Schema markup

- 🔴 **No JSON-LD, microdata, or RDFa** on the homepage or sampled inner pages. Missing types that matter for this site:
  - `Book` / `Product` (title, author, ISBN, offers, `workExample`)
  - `Person` (Saleh Omeir, credentials)
  - `Organization` (Engender Books)
  - `WebSite` + `SearchAction` (optional)
  - `BreadcrumbList`
- 🟡 WordPress REST/`oEmbed` links exist, but they do not substitute for on-page schema.

### robots.txt

Observed at `https://engenderbooks.com/robots.txt`:

```
User-agent: *
Disallow: /wp-admin/
Allow: /wp-admin/admin-ajax.php

Sitemap: https://engenderbooks.com/wp-sitemap.xml
```

- 🟢 Standard WordPress robots file; admin is blocked; sitemap is declared.
- 🟡 No extra rules for `/wp-json/`, `/xmlrpc.php`, `/qsm_quiz/`, or search/filter URLs. Low risk, but plugin quiz permalinks are crawlable.

### Sitemap status

- 🟢 Core sitemap index lives at `https://engenderbooks.com/wp-sitemap.xml` (HTTP 200). `/sitemap.xml` 301s to it.
- 🟢 Child sitemaps present: posts (18), pages (15 loc entries), `qsm_quiz` (3), categories (4), tags (3), post formats.
- 🟡 **Duplicate page URL** in the page sitemap: `https://engenderbooks.com/hired-for-results/self-assessment/` listed twice (different `lastmod`).
- 🟡 **Thin / default taxonomy URLs** are included (`/category/uncategorized/`, `/tag/tagintro/`).
- 🟡 **Quiz CPT URLs** (`/qsm_quiz/...`) sit alongside pretty page URLs for the same quizzes — likely duplicate or near-duplicate content.
- 🟡 No image sitemap, no lastmod strategy beyond WordPress defaults, no SEO plugin sitemap (Yoast/Rank Math not detected).

### Other crawl / index signals

- 🟢 Homepage canonical: `https://engenderbooks.com/`
- 🟢 HTTP → HTTPS 301; `www` → apex 301.
- 🟡 Blog index (`/blog/`) has **no canonical tag**.
- 🟡 `<meta name="robots" content="max-image-preview:large">` only — noindex is not mis-set, but there is no per-page robots control from an SEO plugin.
- 🟡 `xmlrpc.php?rsd` is advertised in `<head>`.
- 🟡 Generator tags expose stack: `WordPress 7.1.3`, `Site Kit by Google 1.189.0`.

---

## 2. Performance baseline

Document: **~131 KB** HTML uncompressed, **~26 KB** gzip (gzip is applied when `Accept-Encoding: gzip` is sent). Inline CSS is large (~69 KB across ~20 `<style>` tags), dominated by block-library + global styles + a pasted custom “navy publisher” stylesheet.

### CSS

| Asset | Size | Notes |
| --- | --- | --- |
| Inline block + global styles | ~69 KB | Render-blocking in `<head>` |
| `twentytwentyfive/style.css?ver=1.3` | 2.5 KB | Theme shell |
| Contact Form 7 `styles.css?ver=6.1.7` | 3.0 KB | Loaded on homepage with **no form** |

- 🟡 Custom CSS in `global-styles-inline-css` defines `.hero-section`, `.main-header`, `.cta-button`, etc., **and also sets `font-family: 'Roboto', sans-serif`**, but Roboto is never loaded. Actual type is Platypi + Ysabeau Office.
- 🟡 Two visual systems compete: Twenty Twenty-Five header (lime/purple gradient, `accent-5`/`accent-6`) vs custom navy (`#0A192F` / `#215dad`) hero CSS.

### JavaScript (homepage)

**First-party / WordPress**

| Script | Size (approx.) |
| --- | --- |
| jQuery 3.7.1 | 88 KB |
| jQuery Migrate 3.4.1 | 14 KB |
| Contact Form 7 + SWV | 26 KB |
| WPConsent frontend | 27 KB |
| Site Kit consent-mode + event providers (CF7, content, WPForms) | ~102 KB |
| WP Consent API | 2 KB |
| Interactivity / navigation / hooks / i18n / emoji | ~55 KB |

**Third-party (external)**

| Script | Size / note |
| --- | --- |
| `googletagmanager.com/gtag/js?id=GT-MRQFTVDP` | async |
| `googletagmanager.com/gtm.js?id=GTM-KJ4PZV3C` | injected in `<head>` |
| `pagead2.googlesyndication.com/pagead/js/adsbygoogle.js` | **~206 KB, requested three times** |
| `cdn.ampproject.org/v0/amp-auto-ads-0.1.js` | 25 KB, on a non-AMP page |

- 🔴 **AdSense is loaded three times** (raw snippet, Site Kit snippet, plus AMP auto-ads). Ads render **before the skip link and header**.
- 🟡 jQuery + Migrate load in `<head>` on a block theme homepage that does not need them for the visible content (driven by CF7).
- 🟡 Site Kit WPForms + CF7 event providers load even when those forms are absent from the homepage.
- 🟢 WordPress speculation rules prefetch is present (conservative).

### Images

| File | Type | Bytes | Notes |
| --- | --- | --- | --- |
| `0000FrontBack-scaled.webp` | WebP | 132 KB | `src` points at **2560w** scaled file; displayed at 600×451. `srcset` exists. |
| `16.webp` | WebP | 29 KB | Second hero cover (duplicate creative). No `srcset` / dimensions. |
| `author-photo.webp` | WebP | 35 KB | No width/height attributes. |
| `favicon-1.png` | PNG | 32 KB | Used as **logo** at 512×512 with `fetchpriority="high"` — competes with LCP. |

- 🟡 Covers are WebP (good format) but the **primary hero image `src` is the 2560px scaled upload**. Browsers that ignore `srcset` download the large file.
- 🟡 **No `loading="lazy"`** on below-the-fold author photo; logo uses `fetchpriority="high"` despite not being the LCP candidate (book cover is).
- 🟡 Two full book-cover treatments above the fold (front/back composite + front cover).
- 🟢 Alt text is present and meaningful on covers and author photo.

### Fonts

Self-hosted WOFF2 from Twenty Twenty-Five (not Google Fonts CDN):

| File | Bytes |
| --- | --- |
| Platypi variable | 71 KB |
| Platypi italic variable | 72 KB |
| Ysabeau Office variable | 167 KB |
| Ysabeau Office italic variable | 133 KB |

- 🟡 **~442 KB of font files** declared; italic faces are likely unused on the homepage. `font-display: fallback` is set (acceptable, not `optional`).
- 🟡 CSS references **Roboto** without a `@font-face` or stylesheet — extra unused declaration, possible FOUT mismatch.

### Caching / compression / headers

- 🟢 HTML gzip works (~131 KB → ~26 KB).
- 🟡 HTML responses omit `Cache-Control` / `Expires` in the headers captured here. LiteSpeed Cache 7.9.1 comment is present (`Page supported by LiteSpeed Cache`).
- 🟡 `X-Powered-By: PHP/8.1.33` leaked. No `Strict-Transport-Security`, `Content-Security-Policy`, `X-Frame-Options`, or `X-Content-Type-Options` on the HTML response.
- 🟡 `cf-edge-cache: cache,platform=wordpress` suggests Cloudflare APO-style hints, but `server: Apache` is what clients see.

---

## 3. WordPress footprint

### Active theme

- 🟢 **Twenty Twenty-Five** `twentytwentyfive` v1.3 (`style.css?ver=1.3`).
- Body class: `wp-theme-twentytwentyfive page-template-page-no-title page-id-8 wp-custom-logo`.
- Homepage uses a **custom page template** (`page-no-title`) plus large amounts of **hand-pasted HTML/CSS** inside the page content (`.hero-section`, `.cta-button`). This is a block theme wearing a static-HTML landing page — redesign should replace this hybrid, not extend it.

### Detected plugins (from HTML + REST namespaces)

| Plugin | Evidence | Version (if exposed) |
| --- | --- | --- |
| Google Site Kit | scripts, generator meta, AdSense/GTM snippets | 1.189.0 |
| Contact Form 7 | `/wp-content/plugins/contact-form-7/`, REST `contact-form-7/v1` | 6.1.7 |
| WPConsent Cookie Banner | `/wpconsent-cookies-banner-privacy-suite/` | hash `e253d813…` |
| WP Consent API | `/wp-consent-api/` | 2.1.0 |
| LiteSpeed Cache | HTML comment + REST `litespeed/v1`,`v3` | 7.9.1 |
| Quiz and Survey Master | REST `quiz-survey-master/*`, `qsm`, sitemap `qsm_quiz` | — |
| WPForms | REST `wpforms/v1`, Site Kit provider + CSS comments | — |
| Wordfence (+ login security) | REST `wordfence/v1`, `wordfence-login-security/v1` | — |
| All-in-One WP Migration | REST `ai1wm/v1` | — |

- 🔴 **Both Contact Form 7 and WPForms are installed (dual form plugins).** Homepage loads CF7 CSS/JS with zero forms; WPForms is visible via REST, Site Kit, and custom CSS. Pick one plugin and dequeue the other globally.
- 🟡 **All-in-One WP Migration REST namespace is publicly advertised** (`/wp-json/` → `ai1wm/v1`). Backup plugins should not be visible on the public API surface.
- 🟡 Default theme + custom CSS is a maintenance risk: theme updates can clash with the inlined navy stylesheet.

### Mobile viewport setup

- 🟢 `<meta name="viewport" content="width=device-width, initial-scale=1">` is present.
- 🟢 `lang="en-US"`, `charset="UTF-8"`.
- 🟢 Navigation is `is-responsive` with an overlay hamburger (`aria-label="Open menu"` / `Close menu`) — Twenty Twenty-Five overlay pattern.
- 🟡 Custom CSS includes `@media` tweaks for `.hero-section` / `.book-title` / `.cta-button`, but the **header is the stock TT5 bar**, so desktop/mobile chrome will not match the navy hero.
- 🟡 Logo `sizes="(max-width: 512px) 100vw, 512px"` on a header mark that is visually much smaller — mobile may download the 512px PNG.

---

## 4. UI / UX

### Navigation

Primary menu (header, responsive overlay):

- Home – HFR
- HIRED FOR RESULTS
  - **FULL_TOC_PAGE**
  - Project Resources & Templates
    - Free Chapter Download
    - Quiz for Ch.7 … (long label)
    - Quiz for Ch.8 … (long label)
    - Quiz for Ch. 10 … (long label)
- Construction CPM Scheduling Book
- Blog
- Contact → About the Author
- Privacy Policy → Cookie Policy

- 🔴 **Placeholder / internal labels in the public menu:** `FULL_TOC_PAGE`, `Home – HFR`. These read as unfinished CMS content.
- 🟡 Quiz items are **sentence-length** and nested three levels deep. Hard to scan on mobile overlay; they belong on the resources page, not in global nav.
- 🟡 Privacy Policy is a top-level item with Cookie Policy nested — legal pages crowding product IA.
- 🟡 Logo sits **inside the nav list**, not as a separate brand lockup. Combined with the site-title H1 in a lime/purple gradient bar, the header does not match the navy hero.
- 🟢 Skip link present. Overlay menu has open/close buttons and ARIA labels.

### Hero section structure

```
[AdSense auto-ads + display unit]   ← before skip link / header
Header (TT5 gradient + site title H1 + overlay nav)
Main
  Front/back cover image (600px, 2560w src)
  #hero.hero-section
    hgroup: H1 book title + H2 subtitle
    value proposition (unrendered Markdown)
    CTA: VIEW DETAILS AND ORDER → /hired-for-results/
    second cover image (16.webp)
  #author-teaser
  #free-chapter-teaser
Footer (logo, tagline, Back to top, “Read to Lead”)
Cookie banner (WPConsent)
```

- 🔴 **Ads occupy the first paint** above the brand and offer. For a book sales site this undercuts trust and LCP.
- 🟡 Two covers + a 70vh hero (`min-height: 70vh` in CSS) make the first CTA compete with images rather than lead.
- 🟡 Value proposition contains literal `**...**` Markdown.
- 🟢 Offer is clear once the user reaches `#hero`: title, audience, outcome, primary CTA.

### Conversion elements

**CTAs**

| Label | Target | Style |
| --- | --- | --- |
| VIEW DETAILS AND ORDER | `/hired-for-results/` | `.cta-button.primary-cta` |
| DOWNLOAD CHAPTER 1 FREE | `/hired-for-results/free-chapter-download/` | `.cta-button.secondary-cta` |
| Read Full Bio & Credentials → | `/contact/about-the-author/` | text link |
| Back to top | `#top` | WP button in footer |

- 🟡 Primary CTA goes to a **details page**, not a retailer/checkout URL. Fine as a two-step funnel, but the homepage never names Amazon, ISBN, price, or format.
- 🟡 Secondary CTA is strong (free chapter) but sits below the author block, not beside the primary button.
- 🟡 No sticky/header CTA, no email capture on the homepage (WPForms exists elsewhere).

**Footer**

- 🔴 Footer is a **theme leftover**: rounded favicon, tagline `EB -> Engender Books publisher`, spacer column, “Back to top”, and the line “Read to Lead”. No footer nav, no contact, no social, no catalog, no legal links (those live only in the header).
- 🟡 `#top` target is not defined as an `id` on `<body>`/`<html>` in the homepage source (href is `#top` while skip target is `#wp--skip-link--target`).

**Trust signals**

- 🟢 Author named with **PMP and PMI-RMP**.
- 🟢 “20+ years” claim and a professional portrait with alt text.
- 🔴 **No reviews, ratings, publisher imprint, ISBN, retailer logos, testimonials, media mentions, or guarantee.** Cookie “Powered by WPConsent” and AdSense units are the most visually persistent third-party chrome — the opposite of trust for a professional book brand.
- 🟡 Cookie copy links Privacy Policy twice in the preferences modal (“Privacy Policy and Privacy Policy”) instead of Privacy + Cookie Policy.

---

## Priority actions

1. 🔴 Write unique `<title>` and meta descriptions; add `og:*` + Twitter cards with the book cover.
2. 🔴 Add JSON-LD for `Book`, `Person`, and `Organization`.
3. 🔴 One H1 per page (book title on home; demote site title to a styled `<p>` or `<span>`).
4. 🔴 Rename `FULL_TOC_PAGE` / `Home – HFR`; flatten quiz links out of global nav.
5. 🔴 Remove or tightly restrict AdSense (and AMP auto-ads) on sales pages; load the script once if ads stay.
6. 🟡 Stop enqueueing CF7/jQuery/Site Kit form providers on pages without forms.
7. 🟡 Subset fonts; drop unused italic faces; remove Roboto reference or load it on purpose.
8. 🟡 Replace TT5 header/footer with a brand-consistent navy publisher chrome; put legal + catalog links in the footer.
9. 🟡 Add price/format/retailer and at least one proof element (review, credential badge, or download count) next to the primary CTA.
10. 🟡 Clean sitemap duplicates (`self-assessment`, `uncategorized`, `qsm_quiz` vs pretty quiz pages).

---

## Appendix A — Homepage heading outline

```
H1 EB → Engender Books          (header site title)
  H1 HIRED FOR RESULTS          (hero)
  H2 Practical Project Management for Engineers
  H3 About the Author: Saleh Omeir, PMP, PMI-RMP
  H3 Test the Book Before You Buy!
  H2 Cookie Consent             (banner)
  H2 Cookie Preferences         (modal)
```

## Appendix B — robots.txt (live)

```
User-agent: *
Disallow: /wp-admin/
Allow: /wp-admin/admin-ajax.php

Sitemap: https://engenderbooks.com/wp-sitemap.xml
```

## Appendix C — Analytics / ads IDs observed

- Google tag: `GT-MRQFTVDP`
- Google Tag Manager: `GTM-KJ4PZV3C`
- AdSense: `ca-pub-8969871609043269` (slot `7919056804`)
- Site verification: `google-site-verification` present
- Consent mode defaults to **denied** for EEA/UK (Site Kit + WPConsent) — 🟢 appropriate default
