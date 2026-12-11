# 0.10.21 — native Java DataPage query correction

Based on 0.10.20. Admin context and metadata are confirmed on the user's 26.3.01 server; JAX-RS principal is absent. Probe creation and cleanup returned ARERR 8790 with `begin 0, end -1, length 3`. The shared query was the strongest suspect, not a confirmed stacktrace diagnosis. Replace it with the record-specific `getRecordInstancesByIdDataPage` map-based query as in BMC's 23.3 AccessRecordInstances example and retain numeric sort from the 26.3 DataPage documentation. No definition, association, ACL, or ordinary UI behavior is intentionally changed beyond the displayed release number. No native identity fallback is added.

Deploy ordinary upgrade in sandbox; do not activate strict RLS. First use `tools/test-rls-pilot.py --member test_user --outsider test_user2 --query-only --confirm-sandbox`. It must confirm admin query with zero matches and normal-user denial. Then rerun without `--query-only`. `--inspect-key RLS-28261e0831874dd6b7409ee7d3eb040f` checks the prior probe without mutation. Query count 2 indicates ambiguity, do not delete manually without review. If any failure remains, get the server stacktrace; query diagnostics do not prove actual RLS. Full production RLS remains unavailable. Real BMC SDK compilation and runtime not performed here.

BMC references:
- https://github.com/bmchelix/innovation-studio-developer/blob/main/23.3/test210500/bundle/src/main/java/com/example/bundle/AccessRecordInstances.java
- https://docs.helixops.ai/bin/Service-Management/Innovation-Suite/BMC-Helix-Innovation-Suite/is263/Developing-applications-by-using-BMC-Helix-Innovation-Studio/Developing-and-deploying-code-based-applications/Customizing-an-application-with-REST-APIs/Retrieving-record-instances-using-REST-API/
