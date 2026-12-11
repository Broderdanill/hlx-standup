> 0.10.19 adds a strict read-only candidate; see RELEASE-0.10.19.md for actual implemented scope and limitations. The following is the historical target design, not current implementation.

# Helix Standup — RLS implementation specification (not activated in 0.8.4)

**Sandbox release only.** This release adds login-aware members and a directory lookup, not server-side meeting authorization. Do not use real confidential meeting notes or grant broad production access until the server-side design and acceptance tests below are implemented. The current record definitions have empty `securityLabels` arrays and no server command service; client-side checks are not a security boundary.

## Design

- Separate a meeting's invited people (including guests) from its access control list. Use a server-derived authenticated login, not a value supplied by the UI. A guest without a real login has no account-level access.
- Introduce a private meeting header with stable meeting ID, profile/team links, immutable creator login, and editable access list. Initialize it with the authenticated creator and the selected, validated User logins; deduplicate. Permit extra access-only users without adding them to the roster. Keep the creator authorized even when excluded from attendance. Administrators retain their platform-defined access. Decide explicitly whether every editor can change the ACL; requested default: yes, retain creator.
- On team/profile configuration rows, grant appropriate native security labels to the team members and owners; allow access-only users enough metadata to open the granted meeting, without exposing other meetings. Do not equate team membership with access to all historical meetings. An explicit historical grant is needed. Template records can remain shared if they contain no private data. Personal preferences must be readable/updatable only by their owner (separate record or separate security policy).
- Keep event ordering/optimistic revision semantics. Each `Helix Standup Event` belongs to exactly one meeting. A server rule/process or trusted Java command service must verify the requester against the meeting ACL before creating any event, derive event actor from the authenticated session, and apply the meeting's security label in the same transaction. Do not allow direct unvalidated creation, modification or deletion of event rows by ordinary users. Ensure no partial event stream is returned to an authorized member. Protect preferences separately. Authorize commands, not merely data access: any authorized member may edit the meeting; preserve facilitator/revision rules for timing controls unless explicitly changed. A facilitator transfer must target an authorized login.
- ACL edits must be a server-side transaction (or a fail-closed migration/maintenance window) updating the meeting and every associated event row, including completed/history/notes rows, not just future events. Serialize ACL edits with new event creation; re-check actor and version under that lock. Never retain old Submitter permissions as an unintended fallback for a revoked member. On authorization loss, clear any cached meeting data and stop polling. Keep persisted history intact and migrate old records with explicit administrator-approved owners and logins; never infer identity from display name or grant Public to empty/unresolved ACLs.
- Prefer native IS Security Labels for regular record definitions. In Record Designer add a label e.g. `StandupAccess` and assign it to ID and other fields as appropriate. For classical AR forms, field 112 plus implicit Assignee Group is the equivalent concept: quoted logins separated by semicolons, e.g. `'dice';'alice'`; escape embedded apostrophes by doubling. Confirm Enable Multiple Assign Groups. Do not assume label IDs or use the same string syntax with IS service tasks: Create/Update Record security-label actions accept lists of users as their own input. Enforce server-side ACL changes and least privilege; do not make a raw ACL field writable by Public. Check row-level security configuration and licensing for ordinary test users. A record definition's label alone is insufficient without correct field permissions and server workflow.

## Required native samples before generating and deploying security definitions

Export **definitions only**, no user data or secrets, from a small sandbox Innovation Studio example with (1) a regular record definition with one security label `StandupAccess` and correct ID/data field permissions, (2) a create/update process or rule setting its user list, and (3) the External Record definition mapped to User (if available). Export from 26.3.01 and confirm compatibility with 26.2.01 or provide both. Include the relevant container, record, rule and process `.def` files. Use the actual version's exported format to build the protected meeting/ACL implementation; do not fabricate unverified `securityLabels` structures or workflow JSON. No RLS migration or activation is performed by this ZIP.

## Server acceptance matrix (not yet run)

Use non-admin accounts A (creator), B (participant), C (uninvited), D (access-only) and an admin. Create a meeting where A is not a speaker. Test through both the UI and direct AR/IS APIs with separate authenticated sessions.

| Test | Expected |
|---|---|
| A and B list/read meeting and all event rows | Both receive the complete same stream |
| C lists/reads by known record ID or known scope | No access, including notes, queue, history, preferences |
| C tries to submit a forged event or overwrite ACL | Rejected by the server, no persistent changes |
| B edits help and A polls | Same text/revision; no duplicated point |
| A grants D without adding a speaker | D can read and edit; no roster change |
| A removes B | B cannot read or write any previous or future row, even ones created by B |
| B already has meeting open when revoked | UI clears data on next authorization check; direct API denies immediately |
| A excluded from speakers | A retains rights |
| Guest with no login | No new access grant |
| New event races with ACL removal | No stale label or unauthorized accepted write |
| Missing/invalid login or empty grant | Fail closed; no public fallback |
| Two simultaneous control commands | At most one accepted at the same revision |
| Migration of existing historical rows | No data loss; no unreviewed grant or partial replay |

## BMC documentation

- Using the Assignee Group and dynamic groups (26.2): https://docs.helixops.ai/bin/Service-Management/Innovation-Suite/BMC-Helix-Innovation-Suite/is262/Administering/Setting-up-users-access-and-preferences/Assigning-permissions-to-access-objects-and-requests/Controlling-access-to-requests/Using-the-Assignee-Group-and-dynamic-groups/
- Using the Request ID field with implicit groups: https://docs.helixops.ai/bin/Service-Management/Innovation-Suite/Remedy-Action-Request-System/ars2002/Administering/Security-administration/Access-control/Access-to-requests/Using-the-Request-ID-field-with-implicit-groups/
- Providing access to record instances by defining security labels (26.3): https://docs.helixops.ai/bin/Service-Management/Innovation-Suite/BMC-Helix-Innovation-Suite/is263/Tailoring-applications-and-automating-processes/Creating-the-definitions-for-a-tailorable-application/Defining-the-application-business-logic-through-processes/Providing-access-to-record-instances-by-defining-security-labels/
