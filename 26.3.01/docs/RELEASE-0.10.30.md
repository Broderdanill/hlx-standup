# 0.10.30 – explicit inherited roster in clean-install data

0.10.29 server report: ATLAS-DAILY has seed revision SEED-ATLAS-DAILY, explicit Member Count=6, and zero children even for Administrator. All 40 fixtures exist, with eight additional records (six members, one request, one user profile). The shipped Profile data omitted field 536871003 (Member Count); duplicate import mode is MERGE. This is consistent with a residual count after seed merge; actual import history is not verified.

- All five seeded Profile records explicitly map integer 536871003 and emit xsi:nil=true to represent inheritance, not an empty explicit roster.
- Existing native record definitions, association definitions, twelve Rules, and ACL values unchanged. No bypass of roster validation, no automatic server deletion, no migration.
- Fresh acceptance checks the inherited-roster field before Java union. Optional --require-clean rejects extra records when testing immediately after a clean install.
- Close application tabs, remove previous application and test data by supported administration means in the disposable sandbox, deploy full package, then run `python3 tools/test-fresh-rls.py --confirm-sandbox --require-clean` before opening the app. A residual inventory is not a clean install.
- Actual SDK build, Helix import/null behavior, and server inheritance acceptance remain unverified for this release. Membership-driven recalculation/revocation, directory, avatar and membership requests remain incomplete.
