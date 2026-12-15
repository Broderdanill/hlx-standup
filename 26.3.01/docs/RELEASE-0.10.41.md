# 0.10.41 — native command input and workflow initialization

Fresh sandbox candidate for SDK 26.2.01 and 26.3.01; based on 0.10.40. Install as a full clean application, not an upgrade. Existing Event, Meeting, configuration record definitions, RLS label assignments, process definition and seed data are unchanged. Only the Meeting Command record definition and its ON_CREATE rule changed.

## Native workflow

The installed component sends Key, description/name/category/scope, team/profile/meeting IDs, command type, expected configuration revisions, control revision and relevant command arguments. It does not submit Version, Enabled, Native Revision or Request Status. Those fields no longer allow anyone to submit, and Submitter retains View only. The first action in `Meeting Command - validate` is a built-in `updateRecord` action on the current `$\ENTRY$`, setting Version=1, Enabled=Y, Native Revision=Key and Request Status=pending. The next action is the existing server-side validation/stamping action. The initialization action follows the native ON_CREATE `updateRecord` shape of the BMC Data Connector 26.3.01 `Set Friendly Name` export. Execution order and protected processor unchanged. No elevation or additional broad permissions are granted.

### Native input mapping

| Command | Native argument fields |
|---|---|
| next, previous, skip, pause, resume, takeover, end | none |
| absent, return | Target ID |
| transfer | Target Login |
| resolve | Target ID, Resolved (native Integer 0/1) |
| add | Member ID, Full Name, Member Login |
| topic | Help Type, Command Text, Speaker ID, People, Quick Flag (native Integer 0/1) |
| speakerHelp | Speaker ID, Previous Help ID, Previous Help Text, Command Text |
| start, reorder | Command List Payload (bounded JSON collection, ID 536871091) |

The Java decoder rejects unexpected populated arguments and invalid flag values before the existing admission/execution logic. Native start transmits attendance selection only: known roster IDs or explicit guest details. The server constructs the actual snapshot, including names, questions, random order and settings, from native records. The browser does not build a parallel snapshot, shuffle attendance or validate prompts in the native start path. Legacy/custom mapping compatibility is unchanged. The client treats a committed server receipt as confirmation; a subsequent inconsistent view now reports a synchronization error, not a rejected command. No automatic retry.

## Scope and limitations

The protected asynchronous process and Java worker remain; their runtime behavior is NOT verified. This is not a fix confirmed to resolve the earlier pending receipt. The new native initialization rule must also be verified on a real server; source and SDK-mock tests cannot verify native action ordering or field permissions at runtime. `Event` remains the authoritative stream and is replayed for display. Completed report persistence still has its earlier implementation. Integer flags are not true Boolean fields. Do not interpret the new fields as a full migration to a native live Meeting model.

## Native-first target architecture (design, not implemented)

- Use Meeting as the current state (Open/Ended, leader, active participant, started/ended/ready timestamps, pause state, revision). Maintain one active instance per profile with a platform-enforced concurrency constraint; verify platform-supported locking/unique-key behavior rather than depending on browser checks.
- Use associated Meeting Participant (queue, position, status, speaking time), Meeting Question and Help records. Snapshot attendance/questions on server at start; do not read changing configuration to reconstruct history.
- A validated native API request triggers Rules/Processes for transitions, time calculation, related record writes and audit. Use native getRecordsByQuery, updateRecord, createRecord, associateRecords and setSecurityLabel when supported. Only retain a narrowly scoped server calculation when native workflow cannot express it safely. Preserve authenticated actor, server timestamps, atomicity and server-side authorization on every transition; do not rely on read access alone to grant writes.
- Apply native RLS to header and every child. Test member, non-leader, administrator and outsider, including revocation, attempts at direct writes, simultaneous control requests and partial-write recovery. Do not broaden public access to protected events/meeting rows.
- After parity and live tests, switch the component to ordinary reads of the Meeting/children and native updates/commands; Event becomes optional audit, not a source for UI replay. Remove the replay cache/checkpoints only after verification. Remove legacy direct writes from the installed component after compatibility requirements are settled.

## Sandbox acceptance

1. Fresh install; inspect Meeting Command definition and the two actions in `Meeting Command - validate` (Initialize Command first). Confirm submitter cannot supply the four workflow-owned fields. Check existing protected Event/child permissions remain unchanged.
2. Start a meeting as a normal member. Check the created command's four workflow-owned fields and RLS Readers Input; if the request returns 403, collect full stacktrace. If status stays pending, inspect native process start independently; do not automatically resubmit.
3. If start is confirmed, test next/previous/pause/resume/end; verify these do not send a JSON body field. Test resolve (0/1), help, add, transfer, absence and reorder. Check the corresponding native fields on submitted commands.
4. Verify outsiders cannot read protected team/meeting rows or start those meetings, and ordinary users cannot change status, ACL or Event rows. Confirm administrative access remains correct.

This package contains complete source and test data for the two SDKs; no actual SDK compilation or live server import was performed here. Offline test status is recorded separately in TEST-RESULTS.md at the package root.
