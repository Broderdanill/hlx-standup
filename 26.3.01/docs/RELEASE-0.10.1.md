# Helix Standup 0.10.1 — native meeting reporting and scrolling

Sandbox candidate for SDK 26.2.01 and 26.3.01. Upgrade BOTH application and library from 0.10.0. Back up definitions and data before deploying. No Git commands are needed. Real SDK compilation, server import, permissions and native timestamp serialization have not been verified. This is not a production security release.

## Layout

- Full-page mode uses a non-scrolling navigation area and one scrolling content area. The header does not overlay the content. Switching pages resets the content scroll position. Geometry reuses measured offsets instead of moving the component based on the current scroll position. Only blank outer padding is reclaimed; a visible native system header must not be hidden. Embedded components can use `fullPage=false`.
- About uses an icon-only button with an accessible label/title; opens the existing dialog. No change to Open Sans or themes.
- Test real Helix route navigation from a long settings page to the shorter statistics page, keyboard scrolling, resize, both themes, and embedded mode. Chromium tests use simulated Helix containers and actual production CSS/geometry, not the live Angular/Helix shell.

## Native completed-meeting reporting

Three new record definitions, bringing the total to 20:

| Record | Purpose |
|---|---|
| Helix Standup Meeting | One completed-meeting projection: meeting/team/profile IDs, names, leader, Ended status, start/end timestamps, duration and source revision |
| Helix Standup Meeting Participant Result | Participant results: IDs, name/login, speaker order, accumulated speaking duration, status and help indicator |
| Helix Standup Help | Individual help/discussion items: meeting and participant IDs, text, kind and resolved/quick/inline flags |

No JSON payload is written to these records. The existing Meeting Participant record remains the original participant snapshot. New reporting definitions are intended for Administrator access; validate actual field and record permissions on the target server. No existing data is deleted. The previous five optional legacy JSON fields remain for 0.10.0 migration.

### Build reporting records

1. Finish all meetings, close all other clients, and take a backup. Run only a single administrator session in a maintenance window; do not allow concurrent meeting edits or maintenance jobs.
2. Open `com.hlx.standup:Helix Standup Administration` and choose **Bygg mötesrecords** in **Native mötesrecords**.
3. The action checks all profile streams (including archived profiles) for active meetings, compares the source again, and materializes completed meetings. Child records are staged under a new revision before the parent is saved and read back. Unchanged projections are skipped. Existing events are not modified.
4. Check the resulting records and compare total duration, participant results and help items against the existing meeting summary. Verify Date/Time fields in actual Helix: the adapter writes epoch seconds, with mocked read-back normalization; real SDK serialization is not verified. Rerun and confirm no duplicate main records for unchanged meetings.
5. For reporting queries, use Meeting ID **and** Native Revision to select children of the committed parent. Older or orphan child revisions may remain after a write failure or rebuild; do not count them as committed results. There is no automatic garbage collection or database-level uniqueness/atomicity guarantee. If interrupted, inspect the error and retry during maintenance; existing events remain readable.

The action is manual: newly finished meetings do not automatically appear in these reporting records until it runs. The existing team/system statistics and live UI still read the event stream. The new Meeting record is a reporting projection, NOT the authority for live state. No live status performance improvement is claimed. This is deliberate to avoid introducing conflicting event/master writes without tested server transactions. The next step is a transactional server-side command model with Meeting as authority, native associations/indexes, unique constraints, RLS on all private records, and incremental statistics; these are not implemented in this release. The application still has client-side access controls only and must not be used for confidential meeting data before server-side RLS is implemented and tested.

## Acceptance

- Verify both bundle versions 0.10.1 and new definitions in Workspace. Check that existing teams, profiles, events and history remain intact. Seed data must be excluded in upgrade mode.
- In two browser sessions, start a meeting, add help, change speaker, finish, and confirm both return to the overview. Compare the summary and reporting records after a maintenance build.
- Ordinary user must not be allowed to invoke maintenance or read/write administrator-only reporting records; verify directly with server APIs as well as UI. Existing private meeting RLS is still outstanding.
- Run `bash test.sh` for offline regression tests; optionally run `python3 tests/test_ui101.py` with Playwright and Chromium installed. These tests are not a substitute for an actual SDK build.
