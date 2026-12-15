# Helix Standup 0.10.60 — Dual SDK, fresh native-RLS installation

Development baseline: verified 0.10.35 source (originally based on the uploaded Codex working tree); 0.10.31: 632 ACL-only sandbox checks passed, 6 ordinary-write checks skipped. Default builds now use native Security Labels on actual ordinary record definitions and include seed data. No migration or server deletion is performed. **Disposable test application only; only selected Team/Profile fields have native Change. Full ordinary writes remain restricted; public directory is visible in the sandbox; ordinary submission and admin approval require acceptance testing.**

## Install and build

Use the accompanying `install-hlx-standup-0.10.60.sh` with the full source ZIP in Downloads. The installer preserves Git and prior builds/releases.

Prerequisites: matching BMC Innovation Studio SDK, Java 17, Maven 3.9.8 recommended, Node 22.23.2, Yarn 1.22.22. SDK path defaults to `~/bmc/sdk/com.bmc.arsys.rx.sdk-<version>`. 26.2.01 Maven repo `~/.m2/hlx-standup-26.2.01`, 26.3.01 `~/.m2/repository`. Override using `HS_SDK_HOME` and `HS_MAVEN_REPO`. No Git commands are run.

```bash
( cd /mnt/storage_disk/projects/git/hlx-standup/26.2.01 || exit 1; bash build.sh --all )
( cd /mnt/storage_disk/projects/git/hlx-standup/26.3.01 || exit 1; bash build.sh --all )
```

Packages: `release/<SDK>/0.10.60/first-deploy-native-rls/com.hlx.standup-0.10.60.zip`. Full package includes definitions, workflow, application and data. For 26.3.01, after the previous test application is absent, `bash deploy.sh --all --first-deploy` can build and deploy with confirmation. For 26.2.01 build ZIP only. Default server `http://ars.sandbox:8008`, user `dice`. No automatic application uninstall. Known ordinary test users `test_user`, `test_user2` must already exist.

## Test after fresh import

```bash
( cd /mnt/storage_disk/projects/git/hlx-standup/26.3.01 || exit 1; python3 tools/test-fresh-rls.py --confirm-sandbox --require-clean )
```

See the SDK-specific README and `docs/RELEASE-0.10.60.md`. Actual definitions are in `app/definitions`. A reference tree `app/legacy-definitions` is used for generation and offline compatibility tests, not default packaging. `tools/stage-fresh-rls.py --check` ensures the actual native definitions and data match the source template. No separate migration step.

User directory mapping defaults to `ARS:User` fields 101 and 8; override with `HS_USER_RECORD`, `HS_USER_LOGIN_FIELD`, `HS_USER_NAME_FIELD` for the target installation. `bash test.sh` runs offline mocks; real SDK build and runtime testing are separate.

0.10.35 retained the 0.10.28 administration redesign, 8 ordinary label rules and the two shared parent-ACL lookup rules from 0.10.29. Two pilot rules and three recalculation rules remain; four directory/request rules from 0.10.32 retained (19 before Codex; 22 now, including two meeting-command rules). Parent Key indexes are unique in the fresh native build. 0.10.34 restored the 0.10.31 dashboard styling and team cards; membership-independent admin approval remains in original meeting settings. The 0.10.41 command record and ON_CREATE rule use typed native inputs and native workflow initialization; the 0.10.42 native state projection is retained; 0.10.43 introduced independent native UI text rows and seven public-view text fields. 0.10.44 consolidates administration into one shell entry with native tabs and a text editor modal, and corrects locked settings navigation. See the release notes for the remaining Event-to-Meeting transition. The installer retires only the former generated ordinary rule files, with backup. See release notes for exact permissions, outstanding features and test status.

Since 0.10.30 the package explicitly maps Profile Member Count (536871003) as NULL in all five demo rows. This preserves the inherited team roster semantics. Run the clean-install check before opening the application; do not merge over old test data. No automatic server deletion or migration.

Run `python3 tools/test-membership-rls.py --confirm-sandbox --write-tests` in a disposable sandbox with other views closed after the clean seed check. The 0.10.31 ACL-only run passed; actual 0.10.60 SDK build/deployment and UI integration remain unverified.

Run `python3 tools/test-directory-join.py --confirm-sandbox --write-tests` to verify the directory, ordinary submission, admin-mediated decision and cleanup. 40 original protected fixtures + 13 public catalog records + 741 global UI-text records. See per-SDK `docs/RELEASE-0.10.60.md`.



# 0.10.59 — ordinary native meeting lifecycle (baseline)

Baseline: 0.10.58, whose isolated Direct Meeting acceptance passed ATLAS and NOVA on the target sandbox. This release intentionally keeps the existing Event model for the ordinary UI. The regular start and all native meeting commands now use an explicit Current User process, not AFTER_CREATE. The isolated sandbox panel and its process are retained as a regression reference; no visual changes except release text.

## Implementation

- Browser submits one private typed Meeting Command through the existing ON_CREATE admission rule, then launches `Helix Standup Process admitted meeting command` once with Command Key. It polls the Event for the exact command revision, verifies its identity and reloads the existing event replay. No privileged browser calls, automatic retry or cleanup.
- Java action plans read-only in Current User context, resolving the trusted membership and configuration. Native Create Record activities write child records and the final Event. Five unconditional ON_CREATE rules independently derive the protected fields and security label input from the admitted command; only the narrow submission fields are exposed. Existing label permissions and label rules remain. The administrator-only maintenance branch preserves existing admin-created data. 30 rules total, 2 processes and 22 associations. No change to fixture data.
- Unique Event claim key arbitrates competing starts and exclusive controls. Event native revision equals the private command key; child records use that exact revision. New unique indexes enforce one Event per command revision and one child per event scope/revision/position. A winner cannot use children staged by another command. The Event rule verifies the complete matching child set before publication. Starts use a deterministic randomized order from the admitted request, so repeated read-only calculations do not reshuffle it.
- Existing replay continues to drive timer, speaker progression, help, history and statistics. The optional pre-existing reporting projections are not newly implemented or made authoritative for ordinary users. Private Meeting Command status `pending` now means admitted; the committed Event is the publication receipt. Do not retry merely because a command remains pending.
- Explicit ordinary process flow is a candidate until real SDK build, native Rule evaluation, concurrency, and complete UI lifecycle are verified. No claim of a cross-record atomic transaction. A failure or losing command may leave unreferenced child rows; retain for inspection. No automatic cleanup. On failure, verify the existing persisted state and Manage Processes before any new action.

## Clean installation and acceptance

Use the paired source installer, manually uninstall the previous disposable test app, and build/deploy as usual. SDK 26.2.01: ZIP build only. SDK 26.3.01: deploy with `bash deploy.sh --all --first-deploy`. No migration.

1. Open the normal dashboard as `test_user` (no test panel). Start ATLAS-DAILY using the ordinary Starta button; keep all five participants and the default questions. Do not retry uncertain actions. Verify the initial speaker and total timer. Next, Previous, then end the meeting. Open its history and statistics.
2. Repeat in NOVA-DAILY with `test_user2` in a separate session observing the same meeting. Check that the second member sees the current speaker and completion. Confirm an outsider cannot read ATLAS. Do not change membership during this initial test.
3. Run `python3 -u tools/test-native-meeting-lifecycle.py --confirm-sandbox --profile ATLAS-DAILY` and the same for NOVA-DAILY. Optional `--start-only` checks publication without requiring the lifecycle actions; `--meeting-id` selects an exact meeting if multiple starts exist. The script is read-only and checks native Event and child counts/revisions, linked admitted command, event sequence and RLS. It does not prove browser timer behavior, simultaneous writes, authorization to control via UI, or statistics presentation. If any test fails, retain records and report the log and process errors. Use the existing separate direct acceptance script for isolated regression testing only.

Offline verification: see root TEST-RESULTS.md. Build and live runtime are separate.

## 0.10.60 — ordinary member settings and no pause

The user confirmed 0.10.59 ATLAS ordinary lifecycle acceptance PASS. NOVA had no matching start owned by the selected ordinary writer; manual observation by the read-only second account succeeded. The new read-only lifecycle script prints excluded owners and rejects pause/resume events. Test with `test_user` as the writer and `test_user2` as the observer.

The installed application's ordinary settings save now updates only the fields already covered by the native Standup Edit label: Team description/avatar and Profile name/randomize/reorder. No parent revision/owner/ACL fields or children are rewritten by this path. Protected roster and question changes still require administrator handling; the UI identifies this restriction. Profile rename also triggers the existing administrator-only directory synchronization rule, so live rename behavior remains a separate verification. No permission grants, elevated service, or license workaround are added. Existing direct diagnostic records and panel are retained pending the settings acceptance. The old replay decoder can still read historical pause/resume events; new ordinary commands are rejected.
