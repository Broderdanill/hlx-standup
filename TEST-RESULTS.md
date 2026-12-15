# 0.10.60 — verification

User-reported 0.10.59 ATLAS ordinary lifecycle acceptance passed. NOVA selection found a start owned by a different account; second user can manually observe a meeting without a write license.

Offline checks run for both SDK targets 26.2.01 and 26.3.01:
- Definition, design lock (explicit settings control-state/message update), association (22), fresh native RLS (11 tests) and archive/package fixture validation (21 tests): PASS. Generated definitions and both seed/reference trees byte-identical to 0.10.59.
- 158 Java ACL/publication assertions per SDK: PASS. New ordinary pause/resume rejection checks exercise admission and scalar decoder; historical replay remains available.
- Strict TypeScript compilation against SDK shape mocks, core and runtime tests (both fixture modes), pilot client tests and server tests: PASS. Ordinary settings tests verify explicit allowed-field writes, no child/revision writes, persisted readback and rejection of protected/mixed settings before any write.
- Remaining preflight groups (AspectJ, archive staging, native/strict RLS staging, policy, auth, native rules, direct start, text admin, startup ACL, directory, server admission and log redaction): PASS in separate runs. Combined test.sh hit the execution limit during package fixture tests, so groups were run separately.
- Python lifecycle script syntax: PASS. No live execution in this environment.

No real BMC SDK compilation or live Helix test performed locally. Java tests use compiler --release 17 and simulated SDK services. The existing Directory publication rule requires administrator handling, so the member Profile rename remains specifically unverified in Helix. Member roster/questions remain restricted. The scalar write is not a distributed transaction; readback and no automatic retry protect against ambiguous responses. Test as a licensed ordinary user; do not bypass license or ACL. Diagnostic records and panel retained intentionally.

Installer unit tests: 7/7 PASS, including repeated installation, backup and retained SDK build trees, target isolation and symlink rejection. Installer recognition explicitly includes 0.10.60.
