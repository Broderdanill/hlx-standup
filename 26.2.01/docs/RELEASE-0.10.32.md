# HLX Standup 0.10.32 — public discovery and native membership requests

## Scope

Baseline 0.10.31 passed 632 real sandbox ACL-lifecycle checks (6 ordinary-write checks skipped). This release keeps the existing 21 protected definitions and native ACL reconciliation. It introduces `Helix Standup Directory` with a separate nine-row demo projection (4 teams, 5 meeting profiles); 40 protected seed records remain unchanged. No migration or upgrade is required or supported for this development release. Remove the old app and its test data yourself before import. No script uninstalls an app or changes Git.

## Data and authorization

- Directory: authenticated Public VIEW on only Display ID, ID, Key, Name, Category, Scope Key, Enabled. No public private-team record, roster, history, avatar, description, ACL, or revision. All directory writes are administrative; no ordinary submit/change/delete. Directory is limited to 2,000 rows per query run; oversized or inconsistent catalogs fail explicitly.
- Three new native directory rules maintain the allowlisted projection on Team/Profile create, name/enabled update, and delete. The fourth native rule validates initial Membership Request submission; 19 rules in total including two pilot rules. Java `DirectoryService` is a registered SDK service. It never escalates caller privilege. Catalog-affecting admin operations use native action execution, and an ordinary rename may be rejected by the admin-only projection action even with a write license. Ordinary administrative writes remain out of scope.
- Membership Request uses native Submitter VIEW and selected `anyUserAllowedToSubmit` fields. The server validates current session, native Created By, requester login, initial status, team/profile, public directory target and duplicate pending requests. No ACL input or direct self-approval. Initial requests are readable by applicant/admin; the existing team ACL reconciliation can subsequently grant current team readers access to the request. Approval/denial in UI is administrator-only. No ordinary CHANGE is granted on request fields. Submit is intended to work without a general write license; actual Helix license/submit behavior must be tested. The native duplicate precheck is not a database-level concurrency guarantee.
- The home tab `Alla team och möten` uses the independent catalog instead of private Team/Profile data. Search both team and meeting names. Requests are per meeting; only the private profile is used for starting/opening meetings. Pending requests are displayed to the applicant. Administrator opens the target meeting settings to decide. The membership is committed before the request status; if status write fails, retrying approval does not duplicate the member. This is not a single atomic approval transaction. Initial requester name is the authenticated login, not a caller-provided display name.
- Existing native RLS grant/revoke and 0.10.30 explicit NULL inherited roster semantics retained. Native seed audit still checks exactly 40 protected rows; new acceptance separately checks the 9 directory rows.

## Install and test

`bash deploy.sh --all --first-deploy` on SDK 26.3.01; `bash build.sh --all` on SDK 26.2.01. Use full source installer first. No Git commands.

```bash
python3 tools/test-fresh-rls.py --confirm-sandbox --require-clean
python3 tools/test-directory-join.py --confirm-sandbox --write-tests
python3 tools/test-membership-rls.py --confirm-sandbox --write-tests --acl-only
```

Run writes only in exclusive disposable sandbox. Directory test checks visible seeds, protected seed isolation, creates a separate HSQA team and meeting, validates create/rename/disable/reenable, tries malformed or forged submissions before valid requests, checks own/other initial request visibility and duplicate denial, publishes an approved roster using native REST and denies the second applicant. It does not execute Angular's approval click. It cleans exact verified synthetic keys and checks projection deletion; a failed projection deletion is reported for admin inspection, not automatically deleted. The test scripts have no access to the actual Helix instance here.

## Verification

Both SDK sources: strict TypeScript compile with SDK shape stubs; 39 core tests; complete mocked runtime integration with legacy and native fixtures (includes outsider with zero private records seeing all 9 entries and submitting); pilot client; 27 directory Java action assertions against mocked SDK; 2 directory metadata/action tests; 9 fresh definition/seed tests; 17 definition tests; 21 synthetic package tests; 42 team ACL assertions; SDK source registration and pure Java tests. Full combined suite reached the execution time limit; targeted suites run separately. No real BMC SDK build/deployment or native 0.10.32 rule execution, no real browser screenshot. Installation checks and checksums run at packaging. Previous 0.10.31 verification does not certify new 0.10.32 rules. Still pending: ordinary write-license/Change certification, ordinary-member approvals, avatar owner rights, full meeting writes, distributed concurrency and atomic approval.
