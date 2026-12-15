# HLX Standup 0.10.67 — SDK 26.2.01

Current release: see `docs/RELEASE-0.10.67.md` for current-user team creation, load-test fixtures, and remaining limitations.

**Default: full fresh native-RLS installation including data.** The app must be absent on the disposable test instance. Do not import this as an upgrade. No database or application is automatically removed by any script.

```bash
bash test.sh --preflight
bash build.sh --all
```

The full deployment ZIP is `release/26.2.01/0.10.67/first-deploy-native-rls/com.hlx.standup-0.10.67.zip`. SDK 26.3.01 may use `bash deploy.sh --all --first-deploy`; this asks for confirmation and credentials. SDK 26.2.01 is ZIP-only in the agreed workflow. Import manually if preferred. Existing accounts `test_user` and `test_user2` must be distinct ordinary users, not Administrators.

`app/definitions/db/record` contains the actual protected definitions; `app/definitions/db/rule` contains 26 rules (8 shared label rules + 3 parent lookup rules + 3 recalculation rules + 2 pilot + 4 directory/request rules + 2 meeting command rules + 4 direct-start rules). `app/legacy-definitions` is a reference tree used only for explicit legacy/offline compatibility and deterministic generation. It is not the default deployment. `python3 tools/stage-fresh-rls.py --check` checks the materialized tree. Do not regenerate casually: it replaces the actual definition tree from the reference and the seed generator.

After clean import, run `python3 tools/test-fresh-rls.py --confirm-sandbox --require-clean`. It checks actual ordinary records, not synthetic RLS probes. No migration or writes. See `docs/RELEASE-0.10.61.md` for current limitations and expected access.

## 0.10.28 — retained UI and security layout
Admin tabs, text editor defaults and reset, settings/history layout, question administration overlay. Shared native View (existing Standup Readers) and restricted Edit labels. Only Team name/description/avatar and Profile name/randomize/reorder receive Change. All membership, revision, owner and ACL fields stay protected. Membership requests, directory and avatar owner writes, ordinary meeting operations and live ACL lifecycle remain incomplete. The FLUX failure has an admin-only diagnostic, not a confirmed fix. Use the clean-install test, login check and `tools/diagnose-hlx-standup.py --confirm-sandbox --write-test` for real field changes and restore in an exclusive disposable sandbox.

## Retained 0.10.34 dashboard
Separate Public read-only Directory and ordinary native membership submission from 0.10.32 are retained. The 0.10.31 dashboard styling, header, Mina team and Sök team are restored. Directory uses original team cards; admin approves and denies in the original meeting settings independent of membership. Actual Helix decision flow remains to be verified. See `docs/RELEASE-0.10.61.md`.

After clean import, test creation of synthetic child rows with native inheritance:

```bash
python3 tools/test-native-inheritance.py --confirm-sandbox --write-tests
```

This creates and deletes uniquely keyed child rows under unreferenced revisions. No real parent revision or roster is changed. `python3 tools/diagnose-hlx-startup.py --confirm-sandbox` independently derives current membership and checks both live header ACL input and Java membership resolution. Its original fixture visibility assertions remain a seed baseline and may intentionally report deviations after changes.

Since 0.10.30 the package explicitly maps Profile Member Count (536871003) as NULL in all five demo rows. This preserves the inherited team roster semantics. Run the clean-install check before opening the application; do not merge over old test data. No automatic server deletion or migration.

## Native membership lifecycle (sandbox only)

After the clean seed check, run `python3 tools/test-membership-rls.py --confirm-sandbox --write-tests` with all other application views closed. It creates a separate HSQA team and deletes only records whose unique keys were verified. The script tests actual native reads, Change access, additions, removal from one/last meeting, history, and a synthetic post-write exception. Do not enable this on a live installation.

## Directory and membership request acceptance

`python3 tools/test-directory-join.py --confirm-sandbox --write-tests` (exclusive disposable sandbox). The 40 original protected fixtures are accompanied by 13 directory records and 741 standalone global UI text rows. Use `--acl-only` on `test-membership-rls.py` if ordinary accounts lack verified write permission.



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

## 0.10.67 — existing custom question text editing

Baseline: 0.10.61 source (runtime acceptance not yet reported), building on the accepted 0.10.60. A licensed ordinary team member can edit the text of one existing custom meeting question per save, independently of other scalar changes. An administrator must first configure the custom question list using the existing administrator settings path. Adding/removing questions, switching custom mode, editing rosters, inactivation and membership approval still require administrative functionality. The separate full question/roster revision publication design is not implemented. This release intentionally does not open parent counts, revision, position, relationship or ACL fields.

The `Profile Question` record gains the existing Standup Edit label with Change on Question (536871041) only. Existing native Edit label workflows include that record; prior admin ACL recalculation still decides the reader list for the current revision. `Helix Standup Profile Question - validate text change` is an ON_UPDATE rule in current-user context. Its Java action is read-only and validates the persisted question identity, current profile and revision, complete child set/positions, current team membership, custom mode, nonblank one-line text (max 250 chars), and absence of an open meeting. No elevated execution, new child creation or ACL mutation is introduced. Existing Event and Meeting Question records are not modified by the question edit. Existing historical pause replay remains compatible, but new pause/resume commands remain disabled.

The UI re-reads the exact current Profile and question row, verifies the record handle, writes only Question, then checks the complete Profile again. It rejects changes to multiple question texts or a mixed question/other-settings save before writing. A failed/uncertain save must not be automatically retried. Optimistic reads do not constitute an atomic compare-and-swap or a cross-record lock: simultaneous configuration changes and meeting starts remain runtime risks to test.

After a fresh installation, sign in as `dice`, enable custom questions for ATLAS-DAILY, and enter exactly two questions `Vad gjorde du igår?` and `Vad gör du idag?`; save. Sign in as `test_user` and edit only the second line to `Vad planerar du idag?`. Save and reopen. Check both question texts, unchanged membership and that no meeting can be paused. Start a single ordinary ATLAS meeting, check the questions, next/previous/end. The new read-only `tools/test-member-custom-questions.py` verifies the current question rows, expected question order, member/outsider read behavior and optionally an unchanged metadata fingerprint captured locally before the edit. The extended `tools/test-native-meeting-lifecycle.py --expected-question ...` verifies the actual persisted meeting snapshot. Repeat `--expected-question` for each expected line. Use `--profile ATLAS-DAILY --confirm-sandbox` for both. `test_user2` remains read-only. Do not edit membership before the seed-membership acceptance test. No server records are modified by these two tests. No automatic server removal or migration is introduced.

Actual BMC SDK compilation, live Rule execution, license enforcement and concurrency are not verified locally. See root TEST-RESULTS.md for offline evidence.

## 0.10.67 — independent custom question configuration

A licensed team member or administrator may enable custom questions directly, add/remove/reorder them, and return to a template. The native Profile field Custom Questions (536871092) stores plain text, one question per line (1–15 lines, maximum 250 characters per line). Custom mode clears Template Key; template mode clears custom text. The existing ON_UPDATE rule validates the full prospective configuration, current membership and absence of an open meeting. The Java RLS field allowlist matches the generated native permissions. Existing membership revision and ACL remain unchanged on question-only saves. The Event snapshot still contains individual Meeting Question records; historical meetings are not rewritten. Existing legacy question records remain for compatibility; the clean install requires no migration. Roster administration remains restricted. Optimistic reads do not guarantee concurrency isolation. Live BMC SDK compilation and execution remain to be tested.
