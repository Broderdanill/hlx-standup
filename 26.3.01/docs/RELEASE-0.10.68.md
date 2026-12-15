# 0.10.68 — focused corrections from 0.10.67

- Replace the inline new-meeting form with a modal matching Create team. Preserve the active team/profile after successful creation; close only on success. No expansion of existing creation rights.
- Fix Directory retirement read-back: project only the five required fields instead of generic private record fields. The previous projection included field 536870918, which is absent from Directory. This addresses the invalid-property warning after retirement, not all retirement failures.
- Preserve HTTP 403 diagnostics for ordinary member retirement. No elevated writes or relaxed permissions. Member retirement and membership list editing remain unresolved: the existing publication path invokes administrator-only ACL/directory operations.
- Include the corrected per-action server admission regression test from 0.10.67 rev2; template administration remains Administrator-only.
- No changes to data model, RLS or generated workflow. Keep test data and other 0.10.67 features. Fresh installation only, no automatic server deletion or retries.

## Verification

Strict TypeScript against mocks and normal/native-seed mocked runtime suites passed for both SDKs. Full offline test runs reached the execution limit and were not completed. No real SDK build or Helix runtime acceptance. See TEST-RESULTS.md at archive root.
