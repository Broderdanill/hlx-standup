# HLX Standup 0.10.23 — team-wide membership and RLS migration preview

Baseline: 0.10.22. The native security-label pilot and native `$USER$` identity were accepted on 26.3.01; ordinary application RLS is NOT active. The server transaction pilot accepted concurrency and idempotency; child rollback was inconclusive. This release intentionally does not switch the production record writer or activate strict RLS.

## Team behavior (compatibility mode)
- Membership in any enabled meeting in a team grants UI access/management across the team's enabled meetings, requests and team statistics; the individual meeting roster still governs attendance. An outsider can discover teams and apply, but cannot open their meetings in the UI.
- Fresh client-side membership recheck reads the current team and active profiles before writes/selected profile polling. Existing compatibility mode direct REST permissions are unchanged; these checks are not a security boundary.
- Ordinary settings and meeting removal reject leaving a team without any linked login. Intentional team deletion remains a separate confirmed action. This guard is not an atomic server transaction.
- Team statistics and enabled meeting history follow current membership. Removed meeting records are retained; their data can be included in the ACL preview via the disabled profile. The normal history UI does not yet expose removed profiles.

## Native policy and migration preview
- `GET /server-access/membership/{profile}` uses the union of current native rosters within the profile's enabled team, without elevation. Roster validation checks counts, IDs, positions, relation keys, enabled state and parent revisions. A missing/invalid native roster can fail closed; this is not a write authorization endpoint.
- Administrator-only `GET /server-rls/team-readers/{team}` returns the validated reader union. `GET /server-rls/policy-inventory/{kind}` returns fixed relationship metadata, never meeting text or avatar data. No production record modifications.
- `tools/preview-team-rls.py` generates a local, owner-only JSON review file, never apply-ready. Current membership applies to historical events/results through stable profile/team relations, including disabled profiles. Request access proposes team readers plus actual submitter when mapped. Unmapped rows, old config children, global configuration and avatars remain unresolved for review. No automatic application. Preview may be stale if writers are active; for consistent migration use a maintenance window. The existing strict migration `rls-admin.py` now uses RX authentication and rejects expired-session denials; strict mode remains sandbox-only and read-only.

## Test on 26.3.01
1. Normal upgrade in sandbox; do not activate strict RLS. Back up data and customized views.
2. Create a test team with two meetings. Add test_user to only one meeting; leave test_user2 outside both. Use normal users with their usual non-admin groups/licences. Verify team management across both meetings, separate attendance, history/statistics, discovery/application, removal and last-member protection in UI.
3. Run `python3 tools/test-team-access.py --member test_user --outsider test_user2 --confirm-sandbox`. It checks actual server membership against all enabled profiles of one matching team and admin endpoint denial. The UI test remains necessary.
4. Run `python3 tools/preview-team-rls.py --output /tmp/hlx-rls-preview-0.10.23.json --confirm-sandbox`. Report summary only, not account-name-containing JSON. No data changes.
5. Run `python3 tools/test-server-pilot.py --user test_user --confirm-sandbox`. Now uses verified RX login. A deterministic rollback revision ID and a nonempty speaker/question/topic snapshot let it query all four record kinds before and after the intentional failure; only explicit 409 or exact Helix-wrapped 409 counts. Synthetic pilot scope is retained as previously; check logs if any failure.

## Remaining production cutover
The public team directory must become a separate minimal read-only projection, with controlled creation and updates; currently the compatibility catalog uses ordinary team/profile records. Implement a supported server write boundary (e.g. validated native process/rule/service tasks) with server-derived identity and membership, atomic writes/ACL updates and native denial of direct mutations. Do not remove the native administrator guard or expose a general privileged write API. Complete global configuration/avatars, archive permissions, audit and multi-node rollback/revocation tests before strict cutover. No changes to definition or data files in this release. No claim of production RLS or real SDK compilation from offline tests.
