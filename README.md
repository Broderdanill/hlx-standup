# Helix Standup 0.10.69 — Dual SDK, fresh native-RLS installation

Current release 0.10.69 (sandbox candidate): private, server-admitted configuration commands for ordinary team members: create a meeting, replace a meeting roster (including inactive members), logically retire a meeting or team. Current User admission and owner check, fixed protected Administrator task, existing native Security Labels and Directory rules. No user role or field ACL changes. Native runtime acceptance pending. Membership application approval remains administrator-only.

Development baseline: verified 0.10.35 source (originally based on the uploaded Codex working tree); 0.10.31: 632 ACL-only sandbox checks passed, 6 ordinary-write checks skipped. Default builds now use native Security Labels on actual ordinary record definitions and include seed data. No migration or server deletion is performed. **Disposable test application only; only selected Team/Profile fields have native Change. Full ordinary writes remain restricted; public directory is visible in the sandbox; ordinary submission and admin approval require acceptance testing.**

## Install and build

Use the accompanying `install-hlx-standup-0.10.69.sh` with the full source ZIP in Downloads. The installer preserves Git and prior builds/releases.

Prerequisites: matching BMC Innovation Studio SDK, Java 17, Maven 3.9.8 recommended, Node 22.23.2, Yarn 1.22.22. SDK path defaults to `~/bmc/sdk/com.bmc.arsys.rx.sdk-<version>`. 26.2.01 Maven repo `~/.m2/hlx-standup-26.2.01`, 26.3.01 `~/.m2/repository`. Override using `HS_SDK_HOME` and `HS_MAVEN_REPO`. No Git commands are run.

```bash
( cd /mnt/storage_disk/projects/git/hlx-standup/26.2.01 || exit 1; bash build.sh --all )
( cd /mnt/storage_disk/projects/git/hlx-standup/26.3.01 || exit 1; bash build.sh --all )
```

Packages: `release/<SDK>/0.10.69/first-deploy-native-rls/com.hlx.standup-0.10.69.zip`. Full package includes definitions, workflow, application and data. For 26.3.01, after the previous test application is absent, `bash deploy.sh --all --first-deploy` can build and deploy with confirmation. For 26.2.01 build ZIP only. Default server `http://ars.sandbox:8008`, user `dice`. No automatic application uninstall. Known ordinary test users `test_user`, `test_user2` must already exist.

## Test after fresh import

```bash
( cd /mnt/storage_disk/projects/git/hlx-standup/26.3.01 || exit 1; python3 tools/test-fresh-rls.py --confirm-sandbox --require-clean )
```

See the SDK-specific README and `docs/RELEASE-0.10.69.md`. Actual definitions are in `app/definitions`. A reference tree `app/legacy-definitions` is used for generation and offline compatibility tests, not default packaging. `tools/stage-fresh-rls.py --check` ensures the actual native definitions and data match the source template. No separate migration step.

User directory mapping defaults to `ARS:User` fields 101 and 8; override with `HS_USER_RECORD`, `HS_USER_LOGIN_FIELD`, `HS_USER_NAME_FIELD` for the target installation. `bash test.sh` runs offline mocks; real SDK build and runtime testing are separate.

0.10.35 retained the 0.10.28 administration redesign, 8 ordinary label rules and the two shared parent-ACL lookup rules from 0.10.29. Two pilot rules and three recalculation rules remain; four directory/request rules from 0.10.32 retained (19 before Codex; 22 now, including two meeting-command rules). Parent Key indexes are unique in the fresh native build. 0.10.34 restored the 0.10.31 dashboard styling and team cards; membership-independent admin approval remains in original meeting settings. The 0.10.41 command record and ON_CREATE rule use typed native inputs and native workflow initialization; the 0.10.42 native state projection is retained; 0.10.43 introduced independent native UI text rows and seven public-view text fields. 0.10.44 consolidates administration into one shell entry with native tabs and a text editor modal, and corrects locked settings navigation. See the release notes for the remaining Event-to-Meeting transition. The installer retires only the former generated ordinary rule files, with backup. See release notes for exact permissions, outstanding features and test status.

Since 0.10.30 the package explicitly maps Profile Member Count (536871003) as NULL in all five demo rows. This preserves the inherited team roster semantics. Run the clean-install check before opening the application; do not merge over old test data. No automatic server deletion or migration.

Run `python3 tools/test-membership-rls.py --confirm-sandbox --write-tests` in a disposable sandbox with other views closed after the clean seed check. The 0.10.31 ACL-only run passed; actual 0.10.61 SDK build/deployment and UI integration remain unverified.

Run `python3 tools/test-directory-join.py --confirm-sandbox --write-tests` to verify the directory, ordinary submission, admin-mediated decision and cleanup. 40 original protected fixtures + 13 public catalog records + 741 global UI-text records. See per-SDK `docs/RELEASE-0.10.61.md`.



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

## 0.10.61 — existing question template selection

Baseline: 0.10.60, whose ordinary scalar settings and meeting lifecycle were accepted by the user. A licensed ordinary team member can now select an actual enabled question template for an existing meeting which uses templates (not custom questions). A single additional Profile field, Template Key (536871004), receives Change through the existing Standup Edit label. `Helix Standup Profile - validate template selection` is an ON_UPDATE rule in current-user context. The validator checks the authenticated membership, active Profile and exact enabled template, complete ordered question rows, and no open meeting in that profile. It performs no record writes. The Profile revision, counts, membership, ACL fields and all children remain protected. Client writes the selected scalar and verifies it by readback. This is not a transactional lock against a simultaneous meeting start.

New pause/resume commands are rejected in both the ordinary and administrator-only pilot path; historical replay remains compatible. The optional diagnostic components are retained. The administrator-only roster, custom questions, inactive member and membership-request publication paths are unchanged. No elevation or license workaround is introduced. Full ordinary membership editing and custom-question publication remain incomplete; they require a separate validated revision/ACL publication design.

After a fresh installation, sign in as `test_user` and select **Kort standup (SHORT)** for ATLAS-DAILY, save and reopen. Run `python3 -u tools/test-member-template-selection.py --confirm-sandbox --profile ATLAS-DAILY --template SHORT`. The read-only test checks the actual saved Profile, unchanged seed revision/counts/ACL, template rows and member/outsider access. Do not edit membership before this seed-specific test. Start a single ordinary ATLAS meeting, check the two questions, next/previous/end, then run `python3 -u tools/test-native-meeting-lifecycle.py --confirm-sandbox --profile ATLAS-DAILY --expected-template SHORT`. The test checks the Event and ordered persisted question snapshot in addition to the existing RLS checks. Repeat with NOVA if desired; test_user2 is read-only and needs no write license. Do not retry an uncertain save or meeting start. No application data are removed by these tests.

Actual SDK compilation, live Rule execution, license enforcement and concurrency are not verified locally. See root TEST-RESULTS.md for offline evidence.

## 0.10.62 — existing custom question text editing

Baseline: 0.10.61 source (runtime acceptance not yet reported), building on the accepted 0.10.60. A licensed ordinary team member can edit the text of one existing custom meeting question per save, independently of other scalar changes. An administrator must first configure the custom question list using the existing administrator settings path. Adding/removing questions, switching custom mode, editing rosters, inactivation and membership approval still require administrative functionality. The separate full question/roster revision publication design is not implemented. This release intentionally does not open parent counts, revision, position, relationship or ACL fields.

The `Profile Question` record gains the existing Standup Edit label with Change on Question (536871041) only. Existing native Edit label workflows include that record; prior admin ACL recalculation still decides the reader list for the current revision. `Helix Standup Profile Question - validate text change` is an ON_UPDATE rule in current-user context. Its Java action is read-only and validates the persisted question identity, current profile and revision, complete child set/positions, current team membership, custom mode, nonblank one-line text (max 250 chars), and absence of an open meeting. No elevated execution, new child creation or ACL mutation is introduced. Existing Event and Meeting Question records are not modified by the question edit. Existing historical pause replay remains compatible, but new pause/resume commands remain disabled.

The UI re-reads the exact current Profile and question row, verifies the record handle, writes only Question, then checks the complete Profile again. It rejects changes to multiple question texts or a mixed question/other-settings save before writing. A failed/uncertain save must not be automatically retried. Optimistic reads do not constitute an atomic compare-and-swap or a cross-record lock: simultaneous configuration changes and meeting starts remain runtime risks to test.

After a fresh installation, sign in as `dice`, enable custom questions for ATLAS-DAILY, and enter exactly two questions `Vad gjorde du igår?` and `Vad gör du idag?`; save. Sign in as `test_user` and edit only the second line to `Vad planerar du idag?`. Save and reopen. Check both question texts, unchanged membership and that no meeting can be paused. Start a single ordinary ATLAS meeting, check the questions, next/previous/end. The new read-only `tools/test-member-custom-questions.py` verifies the current question rows, expected question order, member/outsider read behavior and optionally an unchanged metadata fingerprint captured locally before the edit. The extended `tools/test-native-meeting-lifecycle.py --expected-question ...` verifies the actual persisted meeting snapshot. Repeat `--expected-question` for each expected line. Use `--profile ATLAS-DAILY --confirm-sandbox` for both. `test_user2` remains read-only. Do not edit membership before the seed-membership acceptance test. No server records are modified by these two tests. No automatic server removal or migration is introduced.

Actual BMC SDK compilation, live Rule execution, license enforcement and concurrency are not verified locally. See root TEST-RESULTS.md for offline evidence.

## 0.10.63 — independent custom question configuration

A licensed team member or administrator may enable custom questions directly, add/remove/reorder them, and return to a template. The native Profile field Custom Questions (536871092) stores plain text, one question per line (1–15 lines, maximum 250 characters per line). Custom mode clears Template Key; template mode clears custom text. The existing ON_UPDATE rule validates the full prospective configuration, current membership and absence of an open meeting. The Java RLS field allowlist matches the generated native permissions. Existing membership revision and ACL remain unchanged on question-only saves. The Event snapshot still contains individual Meeting Question records; historical meetings are not rewritten. Existing legacy question records remain for compatibility; the clean install requires no migration. Roster administration remains restricted. Optimistic reads do not guarantee concurrency isolation. Live BMC SDK compilation and execution remain to be tested.

# 0.10.69 — team directory and administration

Baseline: 0.10.63, manually accepted by the user. Clean install only.

- Removed team-local global template administration and the isolated direct meeting test panel, including its designer property. Ordinary team-specific custom questions remain supported.
- Public team directory: server-side team-name search, 300 ms debounce, pages of 25 with one lookahead; only profiles belonging to the current page are fetched. Switch tabs to refresh the directory. Search is by team name. The own-team list renders 25 at a time and polls visible teams only. Initial private data loading and existing 500-row limits remain; this is not full server-side pagination of the private cache.
- Global template administration: searchable table, new/edit dialog, administrator-only writes. Authenticated application users can read the explicitly allowlisted global template fields and question fields (not ACLs); no ordinary write access is added. Existing native template revision publication is reused.
- Native text administration: separate Standardtext column and read-only field; custom override remains editable. Seed defaults are populated from the translation catalogue.
- Removed obsolete popup and diagnostic UI code. Backend pilot records, rules, processes and compatibility paths remain pending dependency review. Ordinary roster administration remains unfinished. No automatic server removal, migration or Git operations.

Acceptance: as test_user verify no global question administration in settings, but own questions work. As dice create and edit a global template, then as test_user select it and start/end a meeting. As dice verify default text and edit/reset an override. Verify search outside the first directory page and load-more with >25 teams if available. Verify own team list and existing settings/meeting flows. SDK compilation and live Helix permissions and paging are not verified locally.
