# HLX Standup 0.10.35 — synchronous meeting commands

Baseline: the user's uploaded `hlx-standup-main.zip` containing the Codex changes to 0.10.34, not the earlier distributed 0.10.34 archive. All HTML, SCSS and view definitions are byte-identical to that baseline. `config/ui-design.sha256` and `tests/test_design_lock.py` enforce the approved design. No record definition, association, seed data, label or existing field permissions changed. The only modified exported definition is `Meeting Command - execute`; deterministic generation is updated as well. 21 native rules remain.

## Implementation

- `Meeting Command - validate` remains ON_CREATE at order 440, in the caller's context. It validates the actor, roster, expected revisions and payload; returns the protected admission stamp.
- `Meeting Command - execute` changes from a five-second timer to ON_CREATE at order 450. The administrator-only service action consumes the current transaction record with the admission stamp, rather than looking up an already committed command. This is a candidate for synchronous execution inside the native submit transaction. No fallback that bypasses workflow or native record permissions is provided.
- Preserve server-derived event keys, unique indexes, current team/profile validation, roster-based access, role and state validation, and event/child readbacks. Writer failures propagate instead of being converted to a business rejection receipt. The actual BMC transaction boundaries and rule execution context require real SDK/runtime verification.
- The application no longer checks `Fixed` or any other license type. Platform licensing and native authorization remain responsible for platform access. No new license-specific tests.
- Client: one submit, one private receipt read, then existing meeting refresh. A missing, foreign, pending, or rejected receipt fails closed; no automatic resubmit. The receipt may identify a server-derived event key distinct from the original command ID.
- Remove redundant client configuration/roster reads on the successful native command path; retain those checks for the legacy path. Refresh configuration on native command failure before recovery. Reuse an inherited team roster only within a single server membership calculation; keep final revision checks and all explicit profile roster checks.
- Timings: browser `[HS] Meeting command timing` includes `type`, `outcome`, `publishMs` (submit + receipt), `refreshMs` (event refresh), `totalMs` (send path, including applicable report work). Server `HS_MEETING_COMMAND` includes type, outcome and elapsed_ms. No new payload, actor, token or password logging in these timing records.
- No UI markup/CSS changes. Intentional double-click prevention remains. Full historical replay, N+1 event loading, report generation and distributed concurrency optimization remain separate follow-up work.

## Local acceptance

1. Clean disposable sandbox installation, after closing all open app views. Install the matching source SDK and build/deploy as in README. Existing deployment is not removed automatically.
2. Before opening the app, `python3 tools/test-fresh-rls.py --confirm-sandbox --require-clean` validates the 40 known protected seed rows. The nine public directory seeds are checked separately by `tools/test-directory-join.py`. Verify directory and ACL lifecycle independently as needed. Ordinary-user functional tests concern app permissions, not specific license types.
3. In the actual UI use `test_user` in Atlas and test start, next/previous, pause/resume and end; open the same meeting as an authorized second user to check synchronization. Verify outsiders do not obtain protected data. Keep the existing intended double-click protection. Test rejected/stale commands and a simultaneous start on a disposable team, with no duplicate active meeting.
4. Open browser DevTools Console (enable Verbose/Debug messages if needed) and filter `[HS] Meeting command timing`. Compare publishMs and refreshMs for start/next/pause/end. Server log filter `HS_MEETING_COMMAND`. Target <2s for start, <1s for normal commands; goals only, no live measurement here. If there is a pending receipt or error, reload before any manual retry and inspect the server rule execution and receipt state. Do not silently restore timer-based execution or loosen RLS.
5. Actual runtime must confirm the validation stamp reaches the next ON_CREATE rule, privileged workflow context works, receipt status commits synchronously, and event/child writes are rolled back if the enclosing submit fails. Offline mocks cannot establish these guarantees.

## Platform reference
BMC Helix Innovation Suite 26.2: *Defining a trigger for a rule* (ON_CREATE versus AFTER_CREATE and execution order); *Creating a custom service in Java* (registered custom rule actions). These establish the design pattern, not a proof of the specific workflow in this sandbox.

SDK: 26.3.01. The 26.2.01 source is supplied for building an install ZIP; 26.3.01 is the user's normal local build/deploy target. No Git operations or automatic server removal.
