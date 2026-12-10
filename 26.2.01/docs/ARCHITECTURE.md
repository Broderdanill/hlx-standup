> **0.10.1:** Read [RELEASE-0.10.1.md](RELEASE-0.10.1.md) for completed-meeting reporting and scroll acceptance.

> **0.10.0 note:** This document describes the earlier event architecture. Persistence is now native typed fields and child records. See [0.10.0 release and migration guide](RELEASE-0.10.0.md) for the current model.

# Architecture and limits

## Ownership

| Native app record | Purpose |
|---|---|
| `com.hlx.standup:Helix Standup Team` | Persistent team roster |
| `com.hlx.standup:Helix Standup Template` | Default and alternate question lists |
| `com.hlx.standup:Helix Standup Profile` | Named standup profile with team, template, overrides and timer settings |
| `com.hlx.standup:Helix Standup Event` | Persistent session action stream, including start snapshots, meeting history and follow-up |

All native definitions, seed rows and application shell/views are owned by `com.hlx.standup`. There are no record definitions or seeds in `com.hlx.standup.lib`. The generic client component receives four record-definition names from View Designer, uses the logged-in Helix session via native record services and renders a projection of the event stream. Its record adapter and deterministic reducer are client-side interaction code, not a server-side business service. There is no separate database. The current login comes from the runtime RxCurrentUserService.get().loginName; the old currentUser view property is ignored and no longer evaluated. Explicit selections are stored in Helix Standup Event with category PREFERENCE and a login-specific hashed scope; Created By is checked against the exact current login. This bucket/filter is not an ACL. Local storage is a per-login fallback for failed preference persistence only. The component's mapping uses fixed native field IDs; other apps can reuse it with compatible record definitions. 

Field mapping (all four records): 379 record GUID, 1 Display ID, 3 Created Date, 2 Created By, 536870913 Key, 536870914 Name, 536870915 Category, 536870916 Scope Key, 536870917 Payload JSON (unlimited character field), 536870918 Version, 536870919 Enabled. Configuration and event JSON are stored in app-owned records. No separate materialized participant/session/parking tables in 0.5.0; the start snapshot and event projection provide these concepts. The event record is excluded from application seed exports. Configuration seed files are initial-install data only.

## Live state

All clients poll `Helix Standup Event` with the same profile scope every two seconds when idle. No overlapping scheduled polls, no per-second writes. The event stream is sorted by server-assigned Display ID (record GUID as tie-break via event ID) and times are derived from server Created Date. The timer uses local clock against the shared timestamp, excludes pauses, continues after limit, and needs reasonably synchronized client/server clocks (NTP). No explicit server clock offset calibration exists. Browser background throttling or network delay may delay updates. The interface shows offline state on errors and blocks writes when disconnected; refresh or wait for poll recovery. The cap is 5000 events per profile and 500 configuration records per record type; this MVP rereads the scoped stream, so use only small test teams, and plan indexes, archival and incremental snapshots for production.

A start event contains the roster, questions, profile and randomized queue. If two starts occur, the first accepted in server Display ID order wins. Other meeting-control events carry the last accepted control revision. Stale control events are ignored in the projection, preventing double advance after two clicks against one revision. Independent topic additions do not change the control revision; both survive. Late or rejected events remain in the native audit log, not in the visible projected state. A record is considered accepted by the client only after a successful replay. This is eventual convergence, not transactional server locking: it assumes unique increasing server Display IDs, complete reads and no direct edits/deletes of event records. Cross-node transaction visibility and actual AR IDs must be validated in sandbox. A write timeout can be ambiguous; refresh before retrying. Settings use read-before-write revision checks; they are not atomic compare-and-set, and a roster + profile save can partially succeed if the second write fails.

## Permissions / next release

No Public writes were added. For a restricted test group, configure actual Helix role mapping, view access, record and field View/Change/Create permissions in Innovation Studio (including reading Display ID, Created Date, Key, Scope Key, payload and version). Give configuration write access only to authorized testers. Verify reading across two separate accounts; inspect native record permissions before broadening access. Helix keeps its own Created By/Modified By; new event actor labels use the evaluated login; legacy actor labels are preserved. The runtime login used in the browser is not a server-side authorization boundary. In this version, role gating and command validation live in the browser projection, and anyone with native change rights can bypass them. Production needs an app-owned server-side command service using the authenticated login, enforcing team membership, facilitator permissions, observer read-only, append-only semantics and concurrency. Do not use this release for confidential or production data. There are no per-user performance rankings, external notifications, scheduling, real People lookup, or automatic speaker switching; the timer is an indicator only. The component uses a native shell and theme variable fallbacks, but actual Helix theme styling has not yet been validated.

## 0.5.0 timing projection

`readyAt` is derived by replay when the queue has no active or waiting participant. It is cleared when the round is reopened by a late or returning participant. The displayed standup duration uses `readyAt`, or the persisted end time for an early end, or the current time while running. This is wall-clock duration (includes pauses); speaker seconds exclude pauses. Explicit end and follow-up resolution are independent of duration. Old event streams are replayed without a migration. Control event timestamps are clamped monotonically within a meeting.

## 0.8.6 personal avatar

Avatar rows use the existing Event record with Category `AVATAR`, Scope Key `AVATAR-<hash of login>`, JSON `{login,avatar}`. Server Created By must match login and scope. Scope hash is not authorization. A new picture is stored once per login, not copied into new meetings. Reads are separate from meeting event streams. Existing embedded avatar values are read-only legacy fallback.
