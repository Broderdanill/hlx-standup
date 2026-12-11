# 0.10.13 – REST namespace hotfix (26.3.01)

This is a build-only compatibility correction based on 0.10.12. All native definitions, security controls, endpoint paths, and event/meeting logic are unchanged. Production RLS and automatic archiving remain inactive/incomplete.

SDK 26.3.01 uses `jakarta.ws.rs` and `jakarta.ws.rs.core`. BMC Helix 26.3.01 adopts Jakarta EE 10. The 26.2.01 source retains the legacy JAX-RS namespace. Do not copy the other SDK's Java sources over this directory. The SDK-generated POM continues to supply the REST implementation; no additional legacy API or Jersey runtime is bundled. The build now invokes the SDK compiler on the bundle before frontend bootstrapping and checks compiled REST resource annotations in the resulting archive. If the SDK does not supply the expected REST API, compilation stops before deployment; inspect the generated bundle POM and dependency tree. No change to global Maven configuration.

Reference: https://docs.helixops.ai/bin/Service-Management/IT-Service-Management/BMC-Helix-ITSM/itsm263/Release-notes-and-notices/26-3-enhancements-and-patches/

Full Helix SDK build and runtime testing must be performed in the target environment. The previous pilot remains isolated; do not activate destructive archive policies or use confidential data before server acceptance tests.
