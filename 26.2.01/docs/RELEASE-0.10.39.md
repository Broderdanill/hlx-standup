# 0.10.39 – native visibility and workflow dispatch candidate

Based on 0.10.38. This is a staged sandbox change, not the full Meeting-as-authoritative-record redesign.

- In native mode ordinary-user visibility follows Helix-returned Team/Profile records (native RLS); no client-side union of sibling rosters is used to infer access. Attendance and administrator UI presentation still use roster/group hints. Server-side membership, leader checks, record permissions and Security Labels are unchanged.
- The installed application always submits Meeting Command through the normal native record API, even if the old View Designer queue option is disabled. Legacy/custom mappings retain compatibility. No direct privileged client Event write route is enabled for the installed mapping.
- ON_CREATE validates every command. AFTER_CREATE now starts its process without duplicating qualification checks. Process is configured asynchronous with a Command ID context key and explicit Service Task execution context. No new public process permission and no weakening of the protected Java action. This dispatch change is a hypothesis; actual Helix runtime behavior is not verified.
- Receipt polling uses the intended 10-second window (up to 34 reads) and clearer messages for pending/rejected/403. No automatic resend.

Native RLS still grants access at team level (union of enabled meeting rosters). Do not interpret a UI change as granting or proving record permissions. Existing Event persistence, membership validation Java code and administrative UI context endpoint remain. Meeting-as-root model, native Boolean migration and fully codeless workflows are not implemented.

## Acceptance
Clean sandbox install. As test_user verify My teams only includes RLS-visible records, start Atlas and inspect the new command receipt. Check Manage Processes using Command ID context key. Test next/end, outsider test_user2 must not read Atlas protected data or submit Atlas commands, and direct Event/ACL modifications remain denied. If pending persists, do not resend or broaden privileges; inspect process configuration, not just client visibility. No production authorization or runtime process execution is claimed.

## Offline verification
`bash test.sh` passed in both SDK source trees (actual SDK and server unavailable). Record, seed-data and options files are byte-identical to 0.10.38. The visual lock baseline changed only for the About version string. No claim is made that the asynchronous process actually starts on a live server.
