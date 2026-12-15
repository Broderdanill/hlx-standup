# 0.10.58 — native process readback hardening (sandbox only)

The 0.10.57 native process created a Running ATLAS-DAILY meeting as an ordinary user in the real 26.3.01 sandbox: 5 participants and 3 questions, with native RLS denial for the outsider. The SDK invocation reported an ambiguous error despite the persisted success. The only failing acceptance assertion was the outsider snapshot returning HTTP 500 instead of 404.

This release keeps the exact process, record definitions, seed data, native rules and associations. The test panel launches once and independently polls the caller's exact snapshot for up to 120 seconds. It reports success only on a matching persisted Running snapshot with nonempty children, irrespective of the SDK response. The read-only snapshot resource now returns explicit JAX-RS 403/404/409/503 responses rather than throwing HTTP exceptions. The server still performs its existing current-user membership checks and native RLS reads. Actual status translation must be verified on Helix. No write retries, deletion, or privilege changes.

The ordinary meeting UI still relies on the Event/Meeting Command model, whereas the test uses isolated Direct Meeting records. The production transition requires a consistent persistence model for all state changes and concurrency, including next/previous/end; switching the regular Start button alone would break the lifecycle. It is not switched in this release. No claim is made that the production meeting lifecycle is fixed.

## Test after fresh deployment

1. Enable the sandbox panel using View Designer: open Helix Standup Dashboard, select the Helix Standup Meeting component, set **Sandbox diagnostics (test data only) → Native process test panel: true / false** to `true`, and save. This setting defaults to false. The existing URL opt-in `hs-direct-test=1` is also supported. Both modes are restricted to ordinary `test_user` and `test_user2`, with server-side authorization unchanged. The setting is presentation-only.
2. Open the dashboard as `test_user`. Select ATLAS-DAILY and click **Starta native process (test)** once. It should report Running, 5 participants, 3 questions. Record the displayed HSQA key. Do not retry an uncertain start.
3. Run `python3 -u tools/test-direct-meeting-start.py --confirm-sandbox --profile ATLAS-DAILY --timeout 120` in the SDK directory. Expected: initiator snapshot HTTP 200; outsider snapshot HTTP 404. HTTP 500 remains a failure. The script is read-only. Add `--meeting-key <displayed HSQA key>` if needed to identify the exact candidate.
4. Open a fresh dashboard session as `test_user`, select NOVA-DAILY (one new candidate for that distinct profile), launch once and run the same read-only test with `--profile NOVA-DAILY`. Both test users are members of NOVA and should receive HTTP 200 on header, child and snapshot reads. Do not create additional candidates for an already-used profile.
5. If verification fails, retain records and inspect Manage Processes and HS_DIRECT_START logs. Disable the optional test panel when finished.

SDK builds and deployment are separate from offline mocks. No live server access from this build environment.
