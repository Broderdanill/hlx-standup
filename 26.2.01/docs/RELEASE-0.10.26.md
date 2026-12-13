# 0.10.26 — Fresh install with actual native Security Labels

The agreed development workflow is now clean installations with seed data, not preservation or migration of old records. 0.10.25's default legacy build and seed-free native profile explain why the labels were not visible on ordinary records after a normal deploy. The **default** in 0.10.26 is `HS_UPGRADE=0 HS_RLS_MODE=native`.

## Contents

* Actual deployable record definitions in `app/definitions/db/record`, with native `Standup Readers` (60020) and label-based View permissions on Display ID and business fields, not just rules. Protected `RLS Readers Input` (536871090) is admin-only. No Public or Submitter field access.
* 42 ordinary native rules plus the 2 verified probe rules. The 42 ordinary rules now include `ON_IMPORT` as well as `ON_CREATE` and `ON_UPDATE`. They read the protected ACL input; the native rule action sets or clears the label on `$ENTRY$`. Seed import options retain `IgnoreRuleExecution=false`.
* 40 native demo records (4 teams, 5 meeting profiles, 16 roster rows, 4 templates, 11 template questions). Known test accounts are linked to roster rows, rather than only display names. Atlas is for test_user, Orion for test_user2, Nova for both, Flux admin-only. Templates are granted to both demo users. Flux's unlinked demonstration participants are deliberate for the negative test. No production authorization model for global templates is inferred from this fixture.
* Actual native definitions are checked in and compared against deterministic generation. `app/legacy-definitions` is a reference source tree, not the default package. The package validator checks actual security metadata, rule registrations, triggers, and native seed data/options. Explicit legacy builds remain available for comparison; direct legacy deployment is blocked.
* `tools/test-fresh-rls.py` verifies 21 record-type metadata checks and expected native ID/DataPage access to all 40 imported records for administrator and both ordinary accounts; checks that the protected field is not readable by normal users. It verifies team reader union against the actual roster. No mutation, no migration.

## Install on disposable sandbox

1. Save/export anything needed from the previous test application, then remove the old application through the supported Workspace/application uninstall procedure yourself. Verify `com.hlx.standup` is absent, and the two ordinary test accounts exist. No script deletes a server application or data.
2. In matching SDK directory run `bash build.sh --all`. Full package is under `release/<SDK>/0.10.26/first-deploy-native-rls/`. Import in Workspace or (26.3.01) run `bash deploy.sh --all --first-deploy`. Do not use `--upgrade`.
3. Inspect Team and Profile record definitions, Security Labels and field permissions. Expect `Standup Readers`, admin-only input 536871090 and the 44 rules. Then run `python3 tools/test-fresh-rls.py --confirm-sandbox` immediately after import, before modifying any data.
4. If metadata fails, wrong package may have been imported. If admin finds records but expected users cannot read them, investigate import trigger execution and server logs. Do NOT re-enable Public to make the application work. Native `ON_IMPORT` is documented by BMC but package import execution/order is still unverified in our server. If it does not execute, the data remains protected (admin-only), not exposed. Report the first failing assertion.

## Deliberate limitations

This version is a **read-only ordinary record RLS acceptance release**, not a production-ready full app. Ordinary member writes, creation of teams, public team directory/search, membership applications and automatic membership-triggered cross-record recalculation are not yet integrated. All 21 ordinary definitions restrict non-admin writes; do not claim that normal users can run or edit meetings. Seed ACLs are prepared at package generation, not derived dynamically from new memberships on server. Native processes and automatic revocation across related records are still required. No historical meeting result rows are included in these 40 fixtures. No legacy migration needed or recommended for the fresh workflow. Both SDK sources ship, but actual SDK build/import and the new fresh seed access checks must run locally. Existing 0.10.24 isolated submit/modify tests passed; they do not prove ON_IMPORT or multi-user ACL behavior on the new ordinary records.

Reference: BMC Defining a trigger for a rule (26.1), supports On Import; BMC Providing access to record instances by defining security labels (26.3). The actual exported native action syntax came from the user's working rule example.

## Offline verification at release

Both SDK trees: 21 synthetic package tests, five fresh RLS definition/data/default tests, four native staging tests, three native probe contract tests, previous definition/association checks, Java core and server-sync tests passed. Full preflight invocations exceeded the execution limit; remaining targeted checks were run separately. No full TypeScript runtime suite rerun for this release. No BMC SDK or server build/import was performed in this environment.
