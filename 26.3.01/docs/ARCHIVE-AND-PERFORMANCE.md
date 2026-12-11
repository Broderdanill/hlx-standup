# Helix Standup – archive and performance design (0.10.9)

## Status and safety
0.10.9 retains the 27 indexes and caching from 0.10.8. It adds automatic completed-meeting reporting, a coverage audit, and optional native/archived reporting and summary reads. See RELEASE-0.10.9.md for setup. It does NOT install or enable archive policies or change the authoritative live event stream. No native association definitions or server RLS are added. Keep archive-and-delete disabled; the default reporting mode still uses events, and the optional reporting path is a sandbox preview. The rest of this document describes the target policy and acceptance plan, not an installed archive implementation.

## Native archive configuration (target architecture)
Use Innovation Studio > Workspace > Helix Standup > Records > Meeting > General Properties > Archiving. Set operation to Archive and delete source record, age 365 days, age field End Time (Date/Time). Add a qualification requiring a final, closed meeting and a complete, verified reporting revision. Verify actual stored status literals and introduce an explicit finalization/readiness flag if necessary. The period is 365 days after completion, not creation or last modification. Start disabled until acceptance tests pass. Use the existing AR System Archive Manager schedule (typically 24 hours, shared across the server); avoid changing global frequency for this app alone. Preserve archives indefinitely until a separate retention policy is approved. Never choose Delete source record alone.

Proposed names (verify generated fully qualified names in the actual environment):

| Source | Archive target | Policy |
|---|---|---|
| Helix Standup Meeting | Helix Standup Meeting_Archive | Parent, 365 days after completed End Time |
| Helix Standup Meeting Participant Result | Helix Standup Meeting Participant Result_Archive | Follow meeting only |
| Helix Standup Help | Helix Standup Help_Archive | Follow meeting only |
| Helix Standup Event | Helix Standup Event_Archive | Only after authoritative meeting migration; verified meeting identity, full stream |
| Helix Standup Meeting Participant / Question / Inactive Member / Reorder Item | respective _Archive | Follow the appropriate meeting/event parent, including exact revision keys |

Keep Team, Profile, Template, User Profile, Membership Request, personal selections and active configuration records live. Do not follow associations from Meeting back to shared master data. Do not independently age out children. Use Selected associations, inspect missing archive definitions, and verify that the whole meeting and its children move together. Legacy events or child rows without verified parent/revision mappings are a blocker. Keep historical display names and question snapshots, not dependencies on mutable master data. Do not discard obsolete staged revisions without checking referential consistency and active writes.

## Required implementation before enabling
1. Implement server-finalized, unique Meeting ID and authoritative live Meeting state with controlled concurrency. Materialize finalized duration, participants and help for every completed meeting. Backfill old history and compare against event replay before switching.
2. Implement native associations from a real exported definition for both SDKs; ensure exact composite keys where needed. Test archiving of parent and children. Verify archived record names, API access, permissions, and indexes in target environment. Do not fabricate archiveDescriptor JSON.
3. Implement a read-only archive adapter for both team and Administrator statistics, plus history details. Use date qualifications on both sources and pagination; use completed meeting end timestamp consistently. Do not use 365-day cutoff as proof that a record has moved: archive jobs can lag, retention policies can differ, and historical data may already be archived. For historical ranges or All time, query both sources; for recent ranges use live only if the policy and archive coverage are verified, otherwise query both. De-duplicate using stable Meeting ID, verify revisions, and never sum already aggregated averages across sources. If either source fails, show explicit incomplete/error status instead of reporting silently understated numbers.
4. Restrict archive access at server level (RLS and API permissions) at least as tightly as live records. Test member, nonmember, guest, admin, former member and direct API calls. Do not expose private historical data through the public catalogue. Archive access is read-only in the client.
5. Test a boundary meeting just before/after 365 days, active meeting older than threshold, interrupted archive, duplicate/in-flight copy, missed schedule, time zone and leap year, archived/deactivated teams, changed member names, long periods and permissions. Compare totals, participant counts and durations before/after archive. Test real AR Server SQL/API logs and index creation. Only enable policy in production after acceptance, backup and rollback plan.

## Scalability in 0.10.9
27 non-unique indexes across 20 record definitions; see docs/index-plan.json for IDs and column order. Existing GUIDs/fields preserved. The native index JSON shape is based on a previous real Helix export. Physical index creation, generated names and query plans still require verification. Indexes add write/storage overhead; measure with real distributions and remove redundant ones only after analysis. No unique constraints added because legacy and staged revisions may coexist. No indexes on avatar/payload strings.

The event cache avoids repeated child hydration on unchanged headers; child verification interval 30 seconds; retain at most 8 cached scopes / 10,000 rows in map. Backoff on polling failure up to 30 seconds. Optional browser diagnostics: `localStorage.setItem('hlx-standup-perf','1')`, disable via `localStorage.removeItem('hlx-standup-perf')`. Logs contain record name, row/page count and elapsed time, not field values. Mock workload: 200 meetings / 2400 events, 65 cold versus 25 warm queries. Not a real server load test. Current live event reads still replay complete stream and cap at 5000 rows per profile. No guarantee of unlimited scale. For a profile with 20 events per meeting, 250 meetings reach this limit. Replace event replay for routine live/status/statistics queries before relying on long-term production use. Archive alone does not solve this issue.

## BMC documentation (checked 2026-12-10)
- https://docs.helixops.ai/bin/Service-Management/Innovation-Suite/BMC-Helix-Innovation-Suite/is262/Tailoring-applications-and-automating-processes/Creating-the-definitions-for-a-tailorable-application/Defining-record-definitions-to-store-and-manage-data/Enabling-record-archiving/
- https://docs.helixops.ai/bin/Service-Management/Innovation-Suite/BMC-Helix-Innovation-Suite/is263/Administering/Managing-data-and-objects/Archiving-data/
