# 0.10.52 — cleanup baseline (not a meeting-start fix)

The 0.10.51 live test accepted the command but did not complete it for an ordinary member. This release intentionally does not claim to resolve that defect. It removes the temporary workflow diagnostics and retired Java write entry point without changing the existing production native process, record permissions, or seed data. No timer is added. Do not deploy merely to retest the same meeting-start failure.

## Removed from runtime per SDK
- 8 HS Workflow Probe records, 9 HS Probe rules, 4 HS Probe processes; corresponding container registrations, generators and runners.
- WorkflowProbeService and its SDK registration.
- Retired administrator-only Process Admitted Standup Meeting Command action; unused Java persistence writer and projection publisher. The projection key helper remains for ACL reconciliation. Historical-row generation lives only in offline test fixtures, not the SDK runtime.
- Installer backs up and retires only explicitly named app-owned paths. No server uninstall or Git operations.

## Remaining dependency
The production process is still Meeting Command -> native process -> Event. It is not safe to delete that process or its records until the replacement Meeting lifecycle supports the complete meeting UI. No generic submit/change grant is added.

## Replacement acceptance contract
1. A member can submit a Meeting with only authorized inputs. Server verifies current membership, immutable team/profile relationship and active-meeting uniqueness; it derives protected fields and security labels. An outsider is denied, including through the native API.
2. Native workflow creates the meeting participants/questions and initializes a committed Running state. No timer or administrator-only Java task. A failed initialization cannot become visible as a successful meeting.
3. Native field updates for next/previous/pause/resume/end and related Help rows are validated on the server against current meeting state, actor and revision. Concurrent operations and stale writes cannot corrupt the queue or duplicate starts.
4. Component reads Meeting and associated rows, not replayed events. Refresh, back/forward, historical data, statistics and membership revocation must still work. Remove Meeting Command, Event-replay and remaining legacy implementation only after this path replaces all their live usages.
5. Live acceptance with dice, test_user and test_user2 (member and nonmember cases), not solely SDK-shape mocks. No old pending commands are replayed.
