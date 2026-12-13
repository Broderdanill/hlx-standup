# HLX Standup 0.10.24 — native-first Rules

Baseline 0.10.23. Two real enabled native Rule definitions, registered in the application container, use the BMC export envelope and the user's Set/Remove Security Label rule action mapping. They apply ONLY to synthetic rows of `Helix Standup Server Pilot Security` with Category `NATIVE_RULE_PROBE`. The existing Java-written `RLS_PROBE` and all ordinary records are unchanged. Rule export serialization uses `$\ENTRY$`, as in the supplied BMC export (editor expression `$ENTRY$`).

| Rule | Events | Order | Action |
|---|---|---|---|
| RLS - Native rule probe grant | ON_CREATE, ON_UPDATE | 500 | Replace `Standup Pilot Readers` with Name (field 536870914) when Enabled=Y |
| RLS - Native rule probe revoke | ON_UPDATE | 510 | Remove all label values when Enabled=N |

Name and Enabled are admin-only inputs in this existing protected test record. Neither grant nor revoke has a Java ACL setter. The admin-only test transport constructs/updates ordinary fields using native Record Service and refuses to touch other rows. It is not a production privileged write endpoint. The original verified Java pilot is still available. No ordinary ACL or association changes. Strict mode is still sandbox-only, read-only for non-admins.

## Sandbox acceptance
Upgrade normally, then verify both rules appear in Workspace > Helix Standup > Rules. Run:

```bash
python3 tools/test-native-rule-rls.py --member test_user --outsider test_user2 --confirm-sandbox
```

The script logs in using verified RX sessions, checks exact release/identity, creates one synthetic record without ACL setters, checks direct native GET and DataPage for all users, denies member modification, replaces the reader, revokes all access, regrants and verifies cleanup. Never use production data. If a failure occurs, retain the terminal output; cleanup tries to remove only the synthetic row. Rule/Record Service execution and import are NOT verified by offline tests. The BMC 26.3 reference confirms serialization structure; 26.2 compatibility must be verified separately. In particular rule action evaluation of `${ruleContext.536870914}` and `removeAll` is a runtime acceptance gate. The supplied BMC package was not redistributed.

## Native-first production design
- Public directory: separate minimum projection of team ID/name/description/avatar, with authenticated search and protected writes; do not expose private Team rows merely for discovery.
- Private records: dynamic team access from union of enabled meeting rosters; all team members equal. Current members see past history; leaving last meeting revokes history access. Personal records need owner-scoped permissions; requests are visible to applicant and current team members.
- Use native record-event Rules on create/update/delete/import, and a shared Process for recalculating access. Keep ACL inputs server-controlled; do not let a client submit trusted member lists or change labels directly. Do not grant Public/Submitter/Assignee broad permissions.
- Use synchronous native workflows and verify rollback, concurrent membership changes, ACL update failures and revocation before activation. Do not use asynchronous after-events as the only revocation protection. Evaluate native security-label propagation or managed groups to avoid rewriting long history on every membership change. Java is reserved for genuinely missing primitives/meeting transactions. No production Process definition or public directory has been implemented in this release; the next step requires the exported Process security-label action mapping and validated native Rule execution. Do not import generic process logic copied from BMC's unrelated Data Connector.
