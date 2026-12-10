# Helix Standup 0.8.3 — Dual SDK

Source-only sandbox release based on 0.8.2 with a new application and library identity. Two independent source trees for SDK 26.2.01 and 26.3.01. No automatic migration or removal of the preceding application. No BMC SDK or server is available in the offline test environment.

## Identity

| | Application | Library |
|---|---|---|
| Display name | Helix Standup | Helix Standup Library |
| Maven groupId | com.hlx | com.hlx.standup |
| Maven artifactId | standup | lib |
| Bundle ID / Java package | com.hlx.standup | com.hlx.standup.lib |
| Version | 0.8.3 | 0.8.3 |

Application records: `Helix Standup Team`, `Helix Standup Template`, `Helix Standup Profile`, `Helix Standup Event`, each scoped to `com.hlx.standup:`. The dashboard is `Helix Standup Dashboard`. The framework-provided `BMC Modern Shell` retains its system name. The optional User directory can be named `Helix Standup User Directory`; create and map it manually. Component type `com-hlx-standup-meeting`, CSS `hs-`, environment prefix `HS_`. All native definition GUIDs, nested view GUIDs and seed record GUIDs are new and consistent between SDKs. Field IDs and demo payloads are preserved.

## Install

Save the source ZIP and `install-hlx-standup-0.8.3-dual-sdk.sh` in `~/Downloads` and run the installer. Default destination `/mnt/storage_disk/projects/git/hlx-standup`. Use a new directory, or one containing only this identity. The installer refuses an unrecognized existing SDK source tree; no deletion, migration or Git commands. It backs up overwritten files outside the repo and preserves `.git`, existing builds, releases and unknown files. Root `.gitignore` and `.gitattributes` are included.

## SDK prerequisites

Java 17, Maven (3.9.8 recommended), Node 22.23.2, Yarn 1.22.22. Default SDK path `~/bmc/sdk/com.bmc.arsys.rx.sdk-<version>`. 26.2.01 uses `~/.m2/hlx-standup-26.2.01`; 26.3.01 uses `~/.m2/repository`. Override using `HS_MAVEN_REPO`, `HS_SDK_HOME`. If the new isolated Maven repository does not yet contain SDK 26.2.01, install it:

```bash
(
 cd "$HOME/bmc/sdk/com.bmc.arsys.rx.sdk-26.2.01/lib" || exit 1
 mvn -Dmaven.repo.local="$HOME/.m2/hlx-standup-26.2.01" clean install
)
```

Alternatively set `HS_MAVEN_REPO` to an already populated, matching SDK repository. AspectJ plugin 1.16.1 pinned in both, Jest DOM 6.9.1 pinned in 26.2.01 only. No bundled lockfile or guaranteed frozen resolution. SDK version must match target server.

## First installation (not upgrade from the old bundle IDs)

```bash
(
 cd /mnt/storage_disk/projects/git/hlx-standup/26.2.01 || exit 1
 bash doctor.sh && bash test.sh --preflight && HS_UPGRADE=0 bash build.sh --all && bash test.sh
)
```

```bash
(
 cd /mnt/storage_disk/projects/git/hlx-standup/26.3.01 || exit 1
 export HELIX_URL=http://ars.sandbox:8008 HELIX_USERNAME=dice
 bash doctor.sh && bash test.sh --preflight && bash deploy.sh --all --first-deploy --reactor
)
```

Library precedes application. Password prompted, not stored. Verify the target SDK and confirm neither new bundle ID exists before first deployment. No old application is modified. For subsequent updates to these new bundle IDs, use `bash deploy.sh --all --upgrade --reactor` (upgrade excludes seeds). `--manual` validates and publishes local archives without deployment; `--built` uses existing SDK targets, not arbitrary release files. HTTPS required except the known sandbox or explicit `HS_ALLOW_HTTP=1`. `test.sh --preflight` runs Python/package/shell checks; `test.sh` also runs TypeScript mock tests. Neither substitutes for real SDK compilation or server acceptance.

## Release archives

Each target writes to `<SDK>/release/<SDK>/0.8.3/first-deploy/` or `upgrade/`, with `com.hlx.standup.lib-0.8.3.zip`, `com.hlx.standup-0.8.3.zip`, and `SHA256SUMS`. ZIPs and checksums are Git-trackable; generated projects and credentials are ignored. No deployable ZIPs are bundled here; generate them locally.

## Changes and limits

The 0.8.2 functionality is retained: optional User directory mapping, login-aware participants, meeting-only guests, editable synchronized help text, collapsed history in settings and UI corrections. Existing data in the old application is NOT migrated. New application includes 4 teams, 4 templates, 5 profiles and no seed events. External integrations and previously configured views must use the new names. Back up old records before any separate migration. This release does not provide private meeting authorization. Do not use confidential meeting data before implementing and validating `docs/RLS-DESIGN.md`. Real builds and server acceptance are necessary on both SDKs; parallel installation with the old bundle is not verified.

See `<SDK>/docs/RELEASE-0.8.3.md`, `ARCHITECTURE.md`, and `ACCEPTANCE.md` for details. Run `python3 test-install.py` from the extracted unmodified source delivery to verify manifest, installer and SDK routing. No Git commands are run by project scripts.
