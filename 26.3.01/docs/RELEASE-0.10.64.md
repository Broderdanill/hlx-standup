# 0.10.64 — team directory and administration

Baseline: 0.10.63, manually accepted by the user. Clean install only.

- Removed team-local global template administration and the isolated direct meeting test panel, including its designer property. Ordinary team-specific custom questions remain supported.
- Public team directory: server-side team-name search, 300 ms debounce, pages of 25 with one lookahead; only profiles belonging to the current page are fetched. Switch tabs to refresh the directory. Search is by team name. The own-team list renders 25 at a time and polls visible teams only. Initial private data loading and existing 500-row limits remain; this is not full server-side pagination of the private cache.
- Global template administration: searchable table, new/edit dialog, administrator-only writes. Authenticated application users can read the explicitly allowlisted global template fields and question fields (not ACLs); no ordinary write access is added. Existing native template revision publication is reused.
- Native text administration: separate Standardtext column and read-only field; custom override remains editable. Seed defaults are populated from the translation catalogue.
- Removed obsolete popup and diagnostic UI code. Backend pilot records, rules, processes and compatibility paths remain pending dependency review. Ordinary roster administration remains unfinished. No automatic server removal, migration or Git operations.

Acceptance: as test_user verify no global question administration in settings, but own questions work. As dice create and edit a global template, then as test_user select it and start/end a meeting. As dice verify default text and edit/reset an override. Verify search outside the first directory page and load-more with >25 teams if available. Verify own team list and existing settings/meeting flows. SDK compilation and live Helix permissions and paging are not verified locally.
