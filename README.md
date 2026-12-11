# Helix Standup 0.10.15 — Dual SDK, single smart application

Based on 0.10.14. Corrects ARERR 12074 by using one key per side in all 20 associations, with 12 using Native Revision alone. Preserves AspectJ Java 17 compiler compatibility, SDK-specific REST namespaces and existing weaving configuration. Retains the integrated Administrator-only Java engine test UI, native security-label acceptance record, and read-only server membership diagnostic. Normal Event engine and existing records are unchanged. Production RLS, ordinary server command cutover and archive activation remain outstanding. Sandbox only: do not use confidential production data. Read `26.2.01/docs/RELEASE-0.10.15.md` before upgrading.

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

One ZIP in `release/<SDK>/0.10.15/upgrade/com.hlx.standup-0.10.15.zip`. First install only if the app does not exist: `HS_UPGRADE=0 bash build.sh --all` or `bash deploy.sh --all --first-deploy`. Existing deployments must use upgrade, which omits seed data. Keep old library installed until both new views work and all legacy dependencies are checked. Do not remove the application. No automatic server removal.

## User mapping

Default direct source candidate: `ARS:User`, fields `101` and `8`. Verify with the target Helix Record Grid; `User` may be the identifier in some contexts. If mapping a native External Record, use its full name and mapped field IDs. Server read permissions apply. To retain an environment-specific mapping through rebuild/deploy, set the following variables before building or deploying the application:

```bash
export HS_USER_RECORD='com.hlx.standup:Helix Standup User Directory'
export HS_USER_LOGIN_FIELD=101
export HS_USER_NAME_FIELD=8
```

The above is an example, not a bundled External Record. Use the actual definition/field IDs. The staging script only updates the generated dashboard file. If you have customized the server view, export/back up the view before upgrades and verify the actual configuration afterward.

