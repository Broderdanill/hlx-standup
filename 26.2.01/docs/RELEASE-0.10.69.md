# 0.10.69 — sandbox configuration-command candidate

- Fixes disabled member roster controls for the installed native process path.
- Creates additional meeting profiles as an admitted private configuration request; creator is the initial member.
- Supports adding, removing, renaming and marking meeting roster members inactive; separate meeting rosters preserved.
- Logical team/meeting retirement uses the same protected publication path; history is retained, no automatic uninstall or record deletion except existing directory projections.
- Current User ON_CREATE admission plus Current User process guard; fixed Administrator task checks protected admission actor, ownership, current membership, expected revisions and active meetings. Only the existing native rules reconcile ACLs and public directory. No caller-supplied ACL or role changes.
- Native receipt is private and not caller-editable; uncertain requests are not automatically repeated. Last linked team member and final meeting cannot be removed individually.
- Retains all 124 test teams, native question templates, design and toast notifications. Membership application approval remains administrator-only. User lookup still uses configured native directory and caller read permissions.
- Actual Helix process task context, transaction rollback, concurrent operations, license behavior, and server rule dispatch require sandbox acceptance. A failure during staged creation may need administrator inspection; do not retry an uncertain command.
- Combined scalar and roster changes are separate operations and may partially save. No production guarantee or migration.
