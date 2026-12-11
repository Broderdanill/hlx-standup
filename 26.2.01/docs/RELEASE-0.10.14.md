# 0.10.14 – AspectJ Java 17 build hotfix

Based on 0.10.13. The actual 26.3.01 log confirms javac succeeds with Jakarta REST, while AspectJ rejects records and pattern matching. Set plugin 1.16.1, build-only aspectjtools 1.9.22.1 and source, target and complianceLevel 17 explicitly in the generated bundle POM. Preserve the existing SDK aspectLibraries, weaving goals, runtime dependencies and transaction annotations. Existing execution and profile configurations are patched; the original generated POM is backed up. Run the SDK Java compiler and the AspectJ default compile execution before Angular bootstrap. The full Maven lifecycle still runs normally. No skip-weaving flags.

The warning about aspectjrt.jar is separate: the SDK supplies a ServiceMix AspectJ bundle. Do not blindly embed or replace runtime JARs in the application. Runtime compatibility, transactions, RLS and REST registration must be verified on the actual server. If precompile reports incompatible SDK aspects, return that exact error; do not bypass weaving. This release does not activate archive deletion or production RLS. No changes to native definitions or Java business logic.

References: https://www.mojohaus.org/aspectj-maven-plugin/usage.html and https://eclipse.dev/aspectj/doc/latest/release/README-1.9.22.html
