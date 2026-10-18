# WPForms / quiz investigation

- Date: 2026-10-18
- Mode: read-only (REST + public HTML). Nothing was changed on the live site.
- Pages checked: `/hired-for-results/free-chapter-download/` (ID 85), `/hired-for-results/resources/` (ID 110), quiz hub and children, trash, plugins, snippets, Super Cache.

## APPLIED — 2026-10-18T02:15:23Z

Both proposed fixes were applied via REST. Super Cache flushed (`Cache Cleared: true`).

| Fix | What changed | Rollback |
| --- | --- | --- |
| A | Snippet 11: removed only the **sitewide** `jquery-migrate` dequeue/deregister. Homepage dequeues, font-display swap, and CSS defer kept. | `audit/history/20261018T021520Z-page-11-snippet-11-pre-wpforms-fix.json` |
| B | Page 125 slug set to `self-assessment-ch-8`. Parent still 112. | `audit/history/20261018T021522Z-page-125-pre-slug-self-assessment-ch-8.json` |

Live verify after flush:

| URL | HTTP | jquery.min.js | wpforms.min.js | wpforms-modern.min.js |
| --- | --- | --- | --- | --- |
| `/hired-for-results/free-chapter-download/` | 200 | yes | yes | yes |
| `/hired-for-results/resources/` | 200 | yes | yes | yes |

Page 125 new URL (child of 112):  
https://engenderbooks.com/hired-for-results/self-assessment/self-assessment-ch-8/  
HTTP 200, title is the Ch.8 quiz (not the hub). `/hired-for-results/self-assessment-ch-8/` canonicalizes to that child URL.

## Issue 1 — WPForms submission broken

### Symptom (confirmed live)

| Check | free-chapter-download (85) | resources (110) |
| --- | --- | --- |
| HTTP | 200 | 200 |
| Shortcode in content | `[wpforms id="225"]` | `[wpforms id="225"]` |
| Form markup / `wpforms-form-225` | present | present |
| `var wpforms_settings = {…}` | present | present |
| `wpforms.min.js` | **missing** | **missing** |
| `wpforms-modern.min.js` | **missing** | **missing** |
| `jquery.min.js` / `jquery-core` / `jquery-migrate` | **all missing** | **all missing** |
| WPForms helper libs (`mailcheck`, `punycode`) | present | present |

Files still exist on disk (HTTP 200):

- `/wp-content/plugins/wpforms-lite/assets/js/frontend/wpforms.min.js`
- `/wp-content/plugins/wpforms-lite/assets/js/frontend/wpforms-modern.min.js`
- `/wp-includes/js/jquery/jquery.min.js`
- `/wp-includes/js/jquery/jquery-migrate.min.js`

They are not printed in the page. This is an enqueue/print failure, not a deleted plugin file and not Cloudflare Rocket Loader (off, as reported).

jQuery is also absent on Contact, the quiz hub, and individual quiz pages. The break is sitewide, not limited to the two download pages.

### What is dequeuing / breaking the chain

**Code Snippet 11** — “EngenderBooks mobile performance” (active, front-end, priority 1).

It runs on every front-end request:

```php
wp_dequeue_script( 'jquery-migrate' );
wp_deregister_script( 'jquery-migrate' );
```

Only after that does it return early unless `is_front_page()` or `is_page( 8 )`. The homepage block also `wp_deregister_script`s `jquery`, `jquery-core`, and `wpforms*`. That homepage-only list is **not** what breaks pages 85 and 110.

WordPress registers the `jquery` handle as a dummy that **depends on `jquery-core` and `jquery-migrate`**. `WP_Dependencies::all_deps()` fails when a dependency is not registered. Then:

1. `jquery` does not print.
2. `wpforms` / `wpforms-modern` (depend on `jquery`) do not print.
3. `wp_localize_script` data for `wpforms_settings` can still appear as an inline blob — matches the admin “WPForms detected JavaScript issue” warning.

No other active snippet dequeues WPForms or jQuery. Snippets 5–8 do Rank Math, JSON-LD, AdSense, and sticky header only.

### Plugins that could strip JS (checked)

| Plugin | Status | Role |
| --- | --- | --- |
| WP Super Cache | active | HTML cache only. Settings: `is_cache_enabled` true, `cache_compression` true (gzip). **No JS minify/combine** fields. `cache_mod_rewrite` false. |
| Cloudflare | active | User confirmed Rocket Loader off. |
| Imagify | active | Images only. |
| WPConsent / WP Consent API | active | Cookie banner; not stripping WPForms core. |
| Site Kit | active | Loads its own event-provider scripts (including a WPForms *tracker*). Does not enqueue WPForms core. |
| Contact Form 7 | active | Still prints `swv` + `index.js` on these pages (unused). Not removing WPForms. |
| Wordfence | **not installed** | No script firewall settings to check. |
| Autoptimize / LiteSpeed Cache / Flying Scripts / Perfmatters | **not installed** | — |

WP Super Cache is not the root cause. It can only freeze a broken HTML snapshot after snippet 11 broke print.

### WPForms forms

| ID | Title | Fields | Used on |
| --- | --- | --- | --- |
| 225 | Subscribe to Download | name, email | pages 85 and 110 |
| 27 | Contact1 | name, email, textarea | not embedded on Contact (page 12 is mailto only) |

REST `/wpforms/v1/forms` did not return created/modified dates. Both forms exist and are not trashed.

Contact Form 7 has one form: ID 14 “Contact form 1” (not used on 85/110).

### Root cause hypothesis (issue 1)

Snippet 11 **deregisters `jquery-migrate` on every front-end page**. That orphans the core `jquery` handle. WPForms core JS is enqueued (settings print) but never output. Admin JS-issue banner is correct.

### Proposed fix (do not apply)

1. Snapshot snippet 11 (Code Snippets GET is enough; keep current code in git / `code/apply_mobile_perf.py`).
2. Edit snippet 11:
   - Remove the **sitewide** `wp_dequeue_script` / `wp_deregister_script( 'jquery-migrate' )`.
   - Keep homepage-only dequeue of CF7 / unused Site Kit form providers.
   - **Do not** deregister `jquery` / `jquery-core` / `jquery-migrate` unless `jquery` deps are rewritten to `jquery-core` only, and never on pages that embed `[wpforms]` or `[qsm]`.
   - Safer homepage rule: dequeue CF7/Site Kit form trackers only; leave jQuery and WPForms registered everywhere.
3. Flush WP Super Cache (`wp_cache_clear_cache()` or settings POST) so 85/110 are not served stale HTML.
4. Verify on 85 and 110: `jquery.min.js`, `wpforms.min.js`, and `wpforms-modern.min.js` in the footer; submit form 225 once.

### Rollback plan (issue 1)

- PUT snippet 11 back to the code in this file / `code/apply_mobile_perf.py`.
- Or deactivate snippet 11 (fonts/CSS defer revert; jQuery/WPForms return immediately).
- Flush Super Cache again.

---

## Issue 2 — “Missing” quiz page

### Not in trash

- Pages `status=trash`: **empty**.
- Posts `status=trash`: **empty**.
- Revisions on 112 / 125 / 110 / 85: **none exposed** via REST.

### Quiz data is still there (Quiz And Survey Master)

Plugin **Quiz And Survey Master** (`quiz-master-next/mlw_quizmaster2`) is **active**.

| QSM ID | Name | Views | Taken | Last activity |
| --- | --- | --- | --- | --- |
| 1 | Quiz for Ch.7 Risk and Quality Management in Engineering Projects | 1065 | 31 | 2025-11-03 |
| 2 | Quiz for Ch.8 Communication & Stakeholder Engagement in Engineering | 579 | 11 | 2025-10-18 |
| 3 | Quiz for Ch. 10 Technical Project Leadership and Team Management | 160 | 4 | 2025-10-18 |

Hub page **112** — *Project Management Self-Assessments* — is published at  
https://engenderbooks.com/hired-for-results/self-assessment/  
It still describes “three critical areas” and links to all three quizzes.

| Page ID | Slug | Status | Permalink | Content |
| --- | --- | --- | --- | --- |
| 112 | `self-assessment` | publish | `/hired-for-results/self-assessment/` | Hub with 3 cards |
| 123 | `quiz-risk` | publish | `/hired-for-results/self-assessment/quiz-risk/` | `[qsm quiz=1]` — **works** (200, QSM JS present) |
| 125 | **(empty slug)** | publish | **same URL as 112** | `[qsm quiz=2]` — **no unique URL** |
| 127 | `quiz-leadership` | publish | `/hired-for-results/self-assessment/quiz-leadership/` | `[qsm quiz=3]` — 200; fewer QSM scripts than quiz 1 (jQuery missing may affect it) |

Ch.8 is also reachable on the QSM CPT permalink (hub card points here):  
https://engenderbooks.com/qsm_quiz/quiz-for-ch-8-communication-stakeholder-engagement-in-engineering/  
HTTP 200, QSM assets present.

About Us / Terms / Privacy “quiz” hits are policy copy, not quiz pages.

### Root cause hypothesis (issue 2)

The three-quiz **hub was not deleted**. What looks “gone”:

1. **Page 125 has an empty `slug`.** WordPress assigns it the parent permalink `/hired-for-results/self-assessment/`, which is already page 112. The Ch.8 *page* never gets its own URL; visitors see the hub, not `[qsm quiz=2]`.
2. The hub’s Ch.8 button already bypasses page 125 and uses the `qsm_quiz` CPT URL — so the quiz itself is not deleted.
3. If the expected UX was “one page with three embedded quizzes,” that layout is not in current content and not in trash/revisions. Only the menu-of-three-links hub exists.
4. Snippet 11’s jQuery break can make QSM quizzes look blank/broken even when the page is found (quiz 3 especially).

### Proposed fix (do not apply)

1. Give page 125 a unique slug (e.g. `quiz-communication`) so it is not a permalink collision with 112.
2. Optionally point the hub Ch.8 card at that child URL for consistency with quiz-risk / quiz-leadership.
3. After issue 1’s jQuery restore, re-check quiz 1 and 3 load and submit.
4. Do not recreate quizzes — QSM IDs 1–3 already have questions and results.

### Rollback plan (issue 2)

- Slug change only: set page 125 slug back to empty / restore previous permalink.
- No form/quiz delete is required for this investigation.

---

## Active plugin list (18)

Active: All-in-One WP Migration, Better Search Replace, Cloudflare, Code Snippets, Contact Form 7, Flamingo, Imagify, Quiz And Survey Master, Rank Math, Site Kit, UpdraftPlus, WPCode Lite, WPConsent, WP Consent API, WP File Manager, WPForms Lite, WP Super Cache.

Inactive: Internal Link Juicer.

Not installed: Wordfence, Autoptimize, LiteSpeed Cache.

## Summary

| Issue | Root cause | Fix later |
| --- | --- | --- |
| WPForms JS missing on 85/110 | Snippet 11 deregisters `jquery-migrate` sitewide → `jquery` + `wpforms` never print | Restore migrate (or retarget jquery deps); flush Super Cache |
| “Quiz page gone” | Hub 112 and QSM quizzes 1–3 still exist; page 125 empty slug collides with 112 | Assign slug to 125; restore jQuery for QSM |
