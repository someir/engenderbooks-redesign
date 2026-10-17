# Homepage layout fixes

- Deployed: 2026-10-17T02:22:41.876581+00:00
- Rollback snapshot: `audit/history/20261017T022232Z-page-8-layout-fixes-predeploy.json`
- Restore: `python3 code/wp_agent.py restore --log audit/history/20261017T022232Z-page-8-layout-fixes-predeploy.json --yes`
- Chrome snippet: 8 (created)
- Live HTTP: 200

Diagnosis: body-level AdSense `<ins>` was injected above the skip link/header;
service cards used constrained Gutenberg columns; header was not sticky.
