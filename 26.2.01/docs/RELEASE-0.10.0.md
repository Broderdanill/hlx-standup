# Helix Standup 0.10.0 — native field persistence (sandbox candidate)

## What changed

Based on 0.9.0. Same bundle IDs, five original record GUIDs, old field IDs and UI/meeting engine. Twelve additional regular Record Definitions. The application stores new data as typed native fields and related rows, never writes a populated Payload JSON field. JSON objects in TypeScript are in-memory DTOs only; `.def`, test fixtures and source manifests are file formats, not database payloads.

| Record (prefix `Helix Standup `) | Role |
|---|---|
| Team | Team header, committed native revision and member count |
| Team Member | Separate member rows: Team ID, Member ID, Full Name, Member Login, Position |
| Profile | Team ID, template, randomize, reorder, custom-question flag, legacy timer compatibility |
| Profile Question | Profile ID, ordered custom question |
| Profile Inactive Member | Profile ID, Member ID |
| Template | Template header and question count |
| Template Question | Template ID, ordered question |
| User Profile | Login Name and Avatar (JPEG data URI, max 16,384 characters) |
| Personal Selection | Login Name, selected Team ID and Profile ID |
| Membership Request | Team ID, Login Name, Full Name and Request Status |
| Event | Native typed action fields, Meeting ID, Profile ID, Actor Login, Event Type, Base Revision, help text and action-specific fields |
| Meeting Participant | Snapshot participant rows of the start event; Meeting ID, Profile ID, participant identity and position |
| Meeting Question | Meeting ID, Profile ID, actual ordered questions |
| Meeting Inactive Member | Snapshot of inactive member IDs |
| Meeting Reorder Item | Ordered IDs for reorder actions |
| Text | UI text manifest |
| Text Value | Text Key, Text Value, one row per override and revision |

Every record's complete native field IDs/types are in `app/definitions/db/record/*.def`. Common `Scope Key` and `Native Revision` are technical links; explicit Team/Profile/Meeting/Template ID fields support native queries. Relationships use character ID fields, not exported Record Associations. Binary flags use integer 0/1; statuses and type codes are character fields. Core AR Created By, Created Date and Display ID remain native. No arbitrary JSON is persisted in native rows. Test seed files contain 4 teams, 5 profiles, 4 templates, 16 members and 11 template questions (40 rows total), all native.

## Consistency model and current limitations

The existing event reducer remains authoritative for meeting state in this version. We intentionally do **not** invent unverified server process/export formats. Event order still comes from the same Event record's server Display ID; actor verification uses Created By. A start event has child participant/question snapshots; help updates remain typed events. Actual current meeting status, cumulative individual speaking times, current help state and historical summaries are still projections, not a separate authoritative Meeting/Help record. No new server processes, associations, dynamic RLS, or unique indexes are supplied. Therefore this is the first stage of the native redesign, not the complete direct-meeting-state architecture originally proposed. Do not treat it as production-authorized. User membership filters are UI logic only.

Collection updates stage related rows under a new unique revision token, read back and validate positions/counts/content, then write the parent last. A failed stage leaves the old revision readable. Four child creates run at a time. Superseded and orphan staged revisions remain in the database, ignored by the reader; do not delete them without a backup and verified cleanup procedure. Native reports must restrict child rows to their parent's committed revision, not count every historical revision. This prevents partial list visibility but is NOT a server-side transaction or compare-and-swap. Simultaneous editors can still race. Native loading uses batched qualifications and explicit fields; history replay still reads events and there is no real performance benchmark. New child rows increase writes at meeting start and configuration changes.

## Upgrade and legacy migration

**Back up the application definitions and all existing record data before deployment. Close all other clients, end all active meetings and use a maintenance window.** Upgrade both library and application together; old clients cannot interpret native rows and must not run against this model. Existing five records retain their original Payload JSON field as OPTIONAL solely for legacy read compatibility. It is not dropped automatically. New records do not define that field. New native writes use revision marker; legacy records without marker are read using the prior JSON shape. On editing a legacy row, stage native values and read back, then clear the original JSON only when the persisted typed values and server identity match. Existing Event records are normalized in place to preserve event ordering and author; this includes legacy avatar, selection and membership-request rows. New avatar, selection and requests use dedicated records; old ones remain in Event even after migration (not relocated across forms). Legacy avatar copies attached to old team snapshots are not replicated into normalized rows; personal avatar records remain usable. Do not delete the old Payload field until all legacy rows have been verified and a later compatibility-removal release is installed.

1. In a sandbox, back up definitions and all records. Stop all meetings and close other clients. Preserve your User mapping using HS_USER_RECORD, HS_USER_LOGIN_FIELD and HS_USER_NAME_FIELD.
2. Install source 0.10.0 and build/deploy both bundles using upgrade mode. Verify the 17 definitions and their field IDs. Upgrade packages omit all seed data.
3. Open `Helix Standup Administration` as Administrator (group ID 1). The Native data migration panel has Inspect and Migrate. Inspect is read-only. It scans legacy definitions (up to 1000 per configuration record, 5000 Event rows) and refuses active meetings or unsupported/malformed data. No production migration if limits are exceeded; plan a separate batch migration instead.
4. Only after backup and verified sandbox acceptance, click Migrate and confirm maintenance conditions. It updates rows in place, stages children, verifies native read-back and preserves record ID, Created By, Created Date and Display ID before clearing legacy JSON. If an error occurs it stops; completed rows stay migrated. Re-inspect, resolve the error and retry only after reviewing the data. A failed child stage leaves an uncommitted revision which is ignored. If a parent read-back fails, legacy JSON remains but the native marker may have been written; investigate/restore the affected row before retrying. Do not run old clients. Verify the native marker and corresponding children before considering migration complete.
5. Re-inspect; expected legacy count 0. Verify all teams, membership, custom questions, avatar, previous meetings/taltid, help and membership requests. Run simultaneous clients and validate administrator access with ordinary users. No automatic server-side backup, transaction or RLS is provided.

## Real-server acceptance is mandatory

The definitions were constructed from existing 0.9.0 exported shapes, not exported from a server running 0.10.0. Validate both SDK builds, definition imports, field lengths, permissions, native field values, queries and actual SDK Angular compilation in a sandbox. No Helix SDK or server was available in the offline test environment. Offline tests check source, synthetic package shapes, core and runtime mock behavior only. The existing 0.9.0 UI is retained, except the admin migration panel and About version. No new live-browser integration tests against Helix were performed.

Next architecture stage: authoritative Meeting header with current speaker, state, time, revision; canonical Meeting Participant rows with cumulative duration, independent Help record; server-side atomic transitions, RLS/Security Labels, native associations, index/qualification performance verification and removal of legacy JSON. This must be implemented against a verified native SDK export/server process contract, not fabricated definitions.
