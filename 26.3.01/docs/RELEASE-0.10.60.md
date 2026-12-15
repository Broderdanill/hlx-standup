# 0.10.60 — settings save and lifecycle hardening

Baseline: 0.10.59, with the actual ATLAS ordinary meeting lifecycle and RLS acceptance PASS in the user's sandbox. NOVA's recorded start was owned by a different account; the user verified that the read-only `test_user2` could follow a meeting manually.

- Ordinary native settings save uses the existing Standup Edit field permissions (Team description/avatar, Profile name/randomize/reorder). It checks the original parent snapshot, writes only changed fields, verifies the persisted result and does not create child revisions. There is no automatic retry. This is optimistic read/compare/write, not an atomic compare-and-swap. Separate Team/Profile writes may partially succeed. No ACL, revision, owner, or role change. The existing administrator-only directory publication action may still reject a Profile name change at runtime; test separately.
- Membership/guest/inactive and question/template changes still require a separately authorized revision workflow; these controls are identified/disabled for ordinary members. Administrator path is unchanged.
- New ordinary pause/resume commands are rejected at the browser command and native server admission boundary; historical replay remains available for compatibility. No pause button is added.
- Lifecycle test uses start, next, previous, end, rejects pause/resume events, and prints excluded starts with meeting ID and known test account ownership. It performs no application writes.
- Record definitions, field permissions, security labels, rules, processes, associations and seed data are unchanged from 0.10.59. Isolated sandbox diagnostics are retained for regression checks; removal is deferred until the settings/lifecycle changes pass on Helix.

## Runtime acceptance

Use the full fresh installation (SDK 26.2.01 ZIP only; SDK 26.3.01 deploy after manual removal of prior disposable test app). As `test_user`, change ATLAS description only and save; reopen and verify. Separately test randomize/reorder, then profile name and public directory consistency. Verify outsider cannot access the private records. If a save fails, capture the browser `[HS] Settings diagnostic` and server logs; do not retry an uncertain save. Start an ordinary NOVA meeting as `test_user`, observe as read-only `test_user2`; next/previous/end as the first account only. Run the lifecycle script for ATLAS and NOVA. Do not assign new write licenses or elevated permissions to run these tests.

Offline evidence is recorded in root TEST-RESULTS.md; real SDK compilation and runtime are not verified locally.
