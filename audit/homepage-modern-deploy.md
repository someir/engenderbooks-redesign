# Homepage modern design deploy

- Deployed: 2026-10-17T00:22:05.227147+00:00
- Target: page ID 8 (https://engenderbooks.com/)
- Source mockup: `design/homepage-modern.html`
- Gutenberg content: `code/content/home-modern.html`
- Rollback snapshot (gitignored JSON): `audit/history/20261017T002200Z-page-8-homepage-modern-predeploy.json`
- Update log (gitignored JSON): `audit/history/20261017T002201Z-page-8-update.json`
- Restore: `python3 code/wp_agent.py restore --log audit/history/20261017T002200Z-page-8-homepage-modern-predeploy.json --yes`
- Live HTTP: 200

History JSON is gitignored. Use the restore command above if the live homepage must be rolled back.

## Warnings

- Page 8 content (hero, books, services, about) is the modern design. The site header/navigation still comes from the Twenty Twenty-Five header template (existing gradient bar). That chrome is not part of page ID 8 and was left unchanged.
- Rollback JSON is gitignored and exists only on the machine that ran the deploy. Keep a local copy of `audit/history/` if you need restore later.
