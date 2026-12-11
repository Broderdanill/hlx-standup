# Helix Standup 0.10.21 — Dual SDK, single smart application

Based on 0.10.20. Changes the shared Java record query to the BMC sample API, adds a read-only synthetic query preflight and stage diagnostics. Default legacy build is NOT production RLS. Strict mode remains manual sandbox-only and read-only for non-admin users. Read `26.3.01/docs/RELEASE-0.10.21.md` and `26.3.01/docs/RELEASE-0.10.19.md` before use.

Install using the included source installer (save ZIP and script in Downloads); preserves .git, releases, old source files and builds. Back up existing data and customized views before deployment.

## SDK prerequisites

Java 17, Maven (3.9.8 recommended), Node 22.23.2, Yarn 1.22.22. Default SDK path `~/bmc/sdk/com.bmc.arsys.rx.sdk-<version>`. 26.2.01 uses `~/.m2/hlx-standup-26.2.01`; 26.3.01 uses `~/.m2/repository`. Override using `HS_MAVEN_REPO`, `HS_SDK_HOME`. If the new isolated Maven repository does not yet contain SDK 26.2.01, install it:

```bash
(
 cd "$HOME/bmc/sdk/com.bmc.arsys.rx.sdk-26.2.01/lib" || exit 1
 mvn -Dmaven.repo.local="$HOME/.m2/hlx-standup-26.2.01" clean install
)
```

Alternatively set `HS_MAVEN_REPO` to an already populated, matching SDK repository. AspectJ plugin 1.16.1 and build-only aspectjtools 1.9.22.1 with Java 17 source/target/compliance pinned in both, Jest DOM 6.9.1 pinned in 26.2.01 only. No bundled lockfile or guaranteed frozen resolution. SDK version must match target server.

## Build and deployment

```bash
( cd /mnt/storage_disk/projects/git/hlx-standup/26.2.01 || exit 1; bash test.sh --preflight && HS_UPGRADE=1 bash build.sh --all )
( cd /mnt/storage_disk/projects/git/hlx-standup/26.3.01 || exit 1; export HELIX_URL=http://ars.sandbox:8008 HELIX_USERNAME=dice; bash deploy.sh --all --upgrade --reactor )
```

One ZIP in `release/<SDK>/0.10.21/upgrade/com.hlx.standup-0.10.21.zip`. First install only if the app does not exist: `HS_UPGRADE=0 bash build.sh --all` or `bash deploy.sh --all --first-deploy`. Existing deployments must use upgrade, which omits seed data. Keep old library installed until both new views work and all legacy dependencies are checked. Do not remove the application. No automatic server removal.

## User mapping

Default direct source candidate: `ARS:User`, fields `101` and `8`. Verify with the target Helix Record Grid; `User` may be the identifier in some contexts. If mapping a native External Record, use its full name and mapped field IDs. Server read permissions apply. To retain an environment-specific mapping through rebuild/deploy, set the following variables before building or deploying the application:

```bash
export HS_USER_RECORD='com.hlx.standup:Helix Standup User Directory'
export HS_USER_LOGIN_FIELD=101
export HS_USER_NAME_FIELD=8
```

The above is an example, not a bundled External Record. Use the actual definition/field IDs. The staging script only updates the generated dashboard file. If you have customized the server view, export/back up the view before upgrades and verify the actual configuration afterward.


## Strict RLS test build

`HS_RLS_MODE=strict HS_UPGRADE=1 bash build.sh --all` in the matching SDK directory. See `docs/RELEASE-0.10.21.md` for migration and verification. This alternative profile is read-only for non-admins and not a production cutover.
