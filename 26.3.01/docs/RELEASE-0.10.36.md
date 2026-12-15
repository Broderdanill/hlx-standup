# Helix Standup 0.10.36 — fresh native RLS source candidate

Based on the verified 0.10.35 source. Retains the synchronous native meeting-command workflow. This is a sandbox source release, not a deployed or fully compiled Helix package.

- Administration exposes Statistics, Texts and Question templates. Maintenance and pilot UI are no longer rendered; existing offline/technical tooling is retained. No automatic server cleanup.
- Edit existing question templates, including name and ordered questions. One to fifteen nonempty questions, up to 250 characters each; existing optimistic revision checks and native staged child writes apply. New revisions inherit the existing template reader list through an additional native ON_CREATE rule and unique Template Key index. No new public grants. Existing restore-missing function is retained. Creating new shared templates from administration is deliberately excluded until initial ACL provisioning is verified. Already started meetings keep their snapshot.
- Inspector: additional light/dark semantic colors for success, warning, danger, action hover and hover text; missing meeting command queue and replay checkpoint options are exposed. Preview shows semantic colors and actual header affordances. Existing property defaults remain compatible.
- Meeting member HTTP 403: added phase markers in the existing validation/execution action to distinguish invocation, successful validation, and execution. Cause is not proven. No permission widening, no bypass, no claim of a fixed member start. Collect these markers and the actual server error in the disposable sandbox. Native Boolean conversion remains pending verified SDK serialization/seed format; Enabled still uses Y/N. Do not treat this as a security production release.
- Actual fresh definitions contain 22 workflow rules; 40 protected and 9 directory seed records retained. No migration or Git operations.

See the previous release notes for baseline architecture. Verify both SDK packages and native RLS on the target server, including template revision reading by ordinary members, denial for unauthorized users, and meeting start as a member. For 26.2.01 build ZIP only; for 26.3.01 build/deploy fresh sandbox.

Offline evidence: SDK 26.3.01 source passed strict TypeScript compilation against SDK shape mocks, 39 core tests, existing mocked runtime tests and 11 fresh RLS definition tests. No live Helix test or new admin editor end-to-end test has been performed.
