# 0.10.48 – temporary native workflow probes

Diagnostic-only release based on 0.10.47. The existing meeting command, process, rules, RLS, demo data and UI are unchanged (except displayed release). This is not a meeting-start fix. Three isolated record definitions, two AFTER_CREATE rules and one synchronous Current User process are added. They only write synthetic probe data to HS Workflow Probe Result. Both routes run concurrently on distinct request definitions; neither is a timer. The probe process mirrors the existing process Execute permission encoding for comparability; no production permission is changed.

After normal clean install in the disposable sandbox, run from SDK directory:

```bash
python3 tools/test-hlx-native-workflow.py --confirm-sandbox --phase all
```

Two accounts, two phases, one POST per account/phase. Each request is unique; the script queries by exact key as administrator and reads the request as its submitter. No automatic POST retries or deletes. Inspect process instances for HS Probe - Native Process using the printed Probe Key (Context Key), not the request ID. Actual SDK import and execution need verification.

Disable HS Probe - Native Create and HS Probe - Start Process to stop the tests. For removal, disable both rules first, delete these two rules, then HS Probe - Native Process and the three HS Workflow Probe records (only synthetic data). In source remove the call to materialize in stage-fresh-rls.py, the generator and test, adjust the expected rule count back to 22 and regenerate. Prefer removal through the next clean source release; no script automatically deletes server definitions.
