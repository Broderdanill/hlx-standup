# Helix Standup 0.10.34 — Dual SDK, fresh native-RLS installation

Development baseline: 0.10.33 (directory retained; original dashboard restored); 0.10.31: 632 ACL-only sandbox checks passed, 6 ordinary-write checks skipped. Default builds now use native Security Labels on actual ordinary record definitions and include seed data. No migration or server deletion is performed. **Disposable test application only; only selected Team/Profile fields have native Change. Full ordinary writes remain restricted; public directory is visible in the sandbox; ordinary submission and admin approval require acceptance testing.**

## Install and build

Use the accompanying `install-hlx-standup-0.10.34-smart-application.sh` with the full source ZIP in Downloads. The installer preserves Git and prior builds/releases.

Prerequisites: matching BMC Innovation Studio SDK, Java 17, Maven 3.9.8 recommended, Node 22.23.2, Yarn 1.22.22. SDK path defaults to `~/bmc/sdk/com.bmc.arsys.rx.sdk-<version>`. 26.2.01 Maven repo `~/.m2/hlx-standup-26.2.01`, 26.3.01 `~/.m2/repository`. Override using `HS_SDK_HOME` and `HS_MAVEN_REPO`. No Git commands are run.

```bash
( cd /mnt/storage_disk/projects/git/hlx-standup/26.2.01 || exit 1; bash build.sh --all )
( cd /mnt/storage_disk/projects/git/hlx-standup/26.3.01 || exit 1; bash build.sh --all )
```

Packages: `release/<SDK>/0.10.34/first-deploy-native-rls/com.hlx.standup-0.10.34.zip`. Full package includes definitions, workflow, application and data. For 26.3.01, after the previous test application is absent, `bash deploy.sh --all --first-deploy` can build and deploy with confirmation. For 26.2.01 build ZIP only. Default server `http://ars.sandbox:8008`, user `dice`. No automatic application uninstall. Known ordinary test users `test_user`, `test_user2` must already exist.

## Test after fresh import

```bash
( cd /mnt/storage_disk/projects/git/hlx-standup/26.3.01 || exit 1; python3 tools/test-fresh-rls.py --confirm-sandbox --require-clean )
```

See the SDK-specific README and `docs/RELEASE-0.10.34.md`. Actual definitions are in `app/definitions`. A reference tree `app/legacy-definitions` is used for generation and offline compatibility tests, not default packaging. `tools/stage-fresh-rls.py --check` ensures the actual native definitions and data match the source template. No separate migration step.

User directory mapping defaults to `ARS:User` fields 101 and 8; override with `HS_USER_RECORD`, `HS_USER_LOGIN_FIELD`, `HS_USER_NAME_FIELD` for the target installation. `bash test.sh` runs offline mocks; real SDK build and runtime testing are separate.

0.10.34 retains the 0.10.28 administration redesign, 8 ordinary label rules and the two shared parent-ACL lookup rules from 0.10.29. Two pilot rules and three recalculation rules remain; four directory/request rules from 0.10.32 retained (19 total). Parent Key indexes are unique in the fresh native build. 0.10.34 restores the 0.10.31 dashboard styling and team cards; membership-independent admin approval remains in original meeting settings. Native definitions and seed data are unchanged. The installer retires only the former generated ordinary rule files, with backup. See release notes for exact permissions, outstanding features and test status.

Since 0.10.30 the package explicitly maps Profile Member Count (536871003) as NULL in all five demo rows. This preserves the inherited team roster semantics. Run the clean-install check before opening the application; do not merge over old test data. No automatic server deletion or migration.

Run `python3 tools/test-membership-rls.py --confirm-sandbox --write-tests` in a disposable sandbox with other views closed after the clean seed check. The 0.10.31 ACL-only run passed; actual 0.10.34 SDK build/deployment and UI integration remain unverified.

Run `python3 tools/test-directory-join.py --confirm-sandbox --write-tests` to verify the directory, ordinary submission, admin-mediated decision and cleanup. 40 protected + 9 public catalog seed records. See per-SDK `docs/RELEASE-0.10.34.md`.
