# Helix Standup 0.10.11 — isolated server engine pilot

## Scope and upgrade
This is a sandbox engineering release for SDK 26.2.01 and 26.3.01, based on 0.10.10. The normal Angular runtime and Event-based engine are unchanged except for the About version. No existing record or view GUID, field ID, historical data or membership is modified. Native archive staging remains disabled and replay checkpoints remain optional. No migration to the pilot is performed.

## New application-owned Java code
`app/server/com/hlx/standup/server/MeetingMachine.java` is a deterministic state transition engine. `PilotStore.java` stores immutable command snapshots, speakers, topics and questions using native records. `PilotResource.java` validates the request, derives the actor from server authentication, computes a SHA-256 digest for idempotent retry, validates expected version, writes and verifies native state. `tools/sync-server.py` registers the resource in the generated SDK application activator; an unknown activator stops the build. The package checker requires the Java classes in the bundle.

Four additional native records: Helix Standup Server Pilot State, Speaker, Topic, Question. Five unique indexes protect the command ID, (Scope Key, Version) and child positions. The existing 20 native associations and all previous indexes are retained. Pilot children are keyed by the immutable snapshot command ID, not by normal meeting or profile IDs. Pilot records have Administrator-only permissions. There are 25 total native records. Timestamps are epoch milliseconds in character fields, not serialized state JSON. Each command currently stores a complete snapshot; this has write amplification and is not a long-term storage model.

## Sandbox acceptance after deployment
Run `bash test.sh` for offline tests. Build the appropriate SDK package with the standard upgrade commands in the root README. On a disposable sandbox only, run:

```bash
python3 tools/test-server-pilot.py --confirm-sandbox --user NORMAL_TEST_LOGIN
```

Replace NORMAL_TEST_LOGIN with an actual non-administrator account. Default URL is http://ars.sandbox:8008 and admin login dice; override using --url/--admin or HELIX_URL/HELIX_USERNAME. Passwords are prompted, not printed. The script creates synthetic PILOT scopes and tests admin access, nonadmin denial via custom and native APIs, same command retry, changed payload rejection, concurrent expected-version commands, persisted end and rollback of synthetic header and children. It does not delete successful synthetic records. Do not use production accounts or data. No actual server test was run during source preparation.

The read-only endpoint `GET /api/com.hlx.standup/server-pilot/security-audit` reports definition-level public field permissions and label names, not effective instance permissions. The pilot requires both server administrator status and an authenticated JAX-RS principal. A mismatch fails closed. All ordinary users are denied; this is not membership-based RLS.

## Evidence and limits
Pure Java tests and generated-project synchronization tests run offline with Java 17. API signatures were additionally checked by javac against available 26.1.01 BMC SDK jars with locally stubbed external JAX-RS/Spring dependencies; those dependencies and SDK jars are not included. Neither actual target SDK is available in this environment. A genuine Maven build, OSGi resource registration, database unique indexes, transaction rollback, authentication and clustered concurrency still require verification on the target server. The transactional annotation and unique indexes express the intended atomicity; do not assume it has been demonstrated.

Remaining production blockers: ordinary-user authorization based on persisted membership, effective server RLS on existing and archive records (including direct API paths), an authoritative live engine integrated in the normal Angular UI, migration and cutover with server-controlled transactions, efficient bounded snapshot retention, verified archive policy activation and real load tests. Do not activate destructive archive policies or remove existing events. On rollback, restore the previous application version using supported Helix upgrade/backup procedures; preserve existing and pilot records and do not uninstall the application. This is not a production security release.
