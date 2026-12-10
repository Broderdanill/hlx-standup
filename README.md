# Helix Standup 0.10.1 — Dual SDK native meeting reporting

**Sandbox candidate based on 0.10.0.** Native field storage for new data with 20 record definitions; typed events remain the meeting authority. Three new records provide verified completed-meeting reporting projections via an explicit administrator maintenance action. Existing Payload JSON fields are optional legacy migration fields. Backup and maintenance window required for upgrade. Read [release guide](26.2.01/docs/RELEASE-0.10.1.md) and [native migration guide](26.2.01/docs/RELEASE-0.10.0.md) before deployment. No real BMC SDK or server was available for offline testing.

## Identity

| | Application | Library |
|---|---|---|
| Display name | Helix Standup | Helix Standup Library |
| Maven groupId | com.hlx | com.hlx.standup |
| Maven artifactId | standup | lib |
| Bundle ID / Java package | com.hlx.standup | com.hlx.standup.lib |
| Version | 0.10.1 | 0.10.1 |

Application definitions and migration details are listed in the native release guide. Bundle IDs and original record GUIDs/field IDs are retained. The new child definitions have stable distinct GUIDs, shared between both SDKs. Native first-install test data contain no JSON payload. Existing installations must use upgrade mode, which excludes demo seeds.

## Install

Save the source ZIP and `install-hlx-standup-0.10.1-dual-sdk.sh` in `~/Downloads` and run the installer. Default destination `/mnt/storage_disk/projects/git/hlx-standup`. Use a new directory, or one containing only this identity. The installer refuses an unrecognized existing SDK source tree; no deletion, migration or Git commands. It backs up overwritten files outside the repo and preserves `.git`, existing builds, releases and unknown files. Root `.gitignore` and `.gitattributes` are included.

## SDK prerequisites

Java 17, Maven (3.9.8 recommended), Node 22.23.2, Yarn 1.22.22. Default SDK path `~/bmc/sdk/com.bmc.arsys.rx.sdk-<version>`. 26.2.01 uses `~/.m2/hlx-standup-26.2.01`; 26.3.01 uses `~/.m2/repository`. Override using `HS_MAVEN_REPO`, `HS_SDK_HOME`. If the new isolated Maven repository does not yet contain SDK 26.2.01, install it:

```bash
(
 cd "$HOME/bmc/sdk/com.bmc.arsys.rx.sdk-26.2.01/lib" || exit 1
 mvn -Dmaven.repo.local="$HOME/.m2/hlx-standup-26.2.01" clean install
)
```

Alternatively set `HS_MAVEN_REPO` to an already populated, matching SDK repository. AspectJ plugin 1.16.1 pinned in both, Jest DOM 6.9.1 pinned in 26.2.01 only. No bundled lockfile or guaranteed frozen resolution. SDK version must match target server.

## Build and deployment

For existing Helix Standup 0.10.0, use `HS_UPGRADE=1 bash build.sh --all` for SDK 26.2.01 or `bash deploy.sh --all --upgrade --reactor` for SDK 26.3.01. First-install commands below apply only if the Helix Standup bundle IDs are absent.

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

Each target writes to `<SDK>/release/<SDK>/0.10.1/first-deploy/` or `upgrade/`, with `com.hlx.standup.lib-0.10.1.zip`, `com.hlx.standup-0.10.1.zip`, and `SHA256SUMS`. ZIPs and checksums are Git-trackable; generated projects and credentials are ignored. No deployable ZIPs are bundled here; generate them locally.

## User mapping

Default direct source candidate: `ARS:User`, fields `101` and `8`. Verify with the target Helix Record Grid; `User` may be the identifier in some contexts. If mapping a native External Record, use its full name and mapped field IDs. Server read permissions apply. To retain an environment-specific mapping through rebuild/deploy, set the following variables before building or deploying both bundles:

```bash
export HS_USER_RECORD='com.hlx.standup:Helix Standup User Directory'
export HS_USER_LOGIN_FIELD=101
export HS_USER_NAME_FIELD=8
```

The above is an example, not a bundled External Record. Use the actual definition/field IDs. The staging script only updates the generated dashboard file. If you have customized the server view, export/back up the view before upgrades and verify the actual configuration afterward.

## Historical changes and limits (pre-0.10.0)

0.8.6 fixed an active-speaker Angular template reference collision, normalizes User mapping and uses native DataPage POST where available, adds personal profile avatar storage and full-bleed/compact layout, and guards page repetition. See release notes for exact validation boundaries. No new native records, fields or GUIDs; no meeting RLS or server-enforced avatar ownership added.

0.8.5 introduces a member-filtered home screen, attendance and inactive members, avatars, dark mode, previous speaker with a two-second navigation lock, history navigation, total elapsed timer without sound or warnings, and separate administration/text configuration. **Native meeting RLS is not active.** The new Administration view and Text record are deployment candidates: validate permissions with ordinary users on a real Helix server before use. See release notes.

0.8.4 adds logical team removal, current user display-name resolution, removes the Sandbox label, caches unchanged event projections and avoids unchanged profile writes. Team removal sets Enabled=N on the team; child records and history remain in the database. Active meetings are checked across all profiles before removal. There is no atomic server transaction or RLS for this action; concurrent start/removal and stale old clients require server-side enforcement before production. Existing record permissions apply.

The 0.8.2 functionality is retained: optional User directory mapping, login-aware participants, meeting-only guests, editable synchronized help text, collapsed history in settings and UI corrections. Existing data in the old application is NOT migrated. New application includes 4 teams, 4 templates, 5 profiles and no seed events. External integrations and previously configured views must use the new names. Back up old records before any separate migration. This release does not provide private meeting authorization. Do not use confidential meeting data before implementing and validating `docs/RLS-DESIGN.md`. Real builds and server acceptance are necessary on both SDKs; parallel installation with the old bundle is not verified.

See `<SDK>/docs/RELEASE-0.10.0.md`, `ARCHITECTURE.md`, and `ACCEPTANCE.md` for details. Run `python3 test-install.py` from the extracted unmodified source delivery to verify manifest, installer and SDK routing. No Git commands are run by project scripts.

## 0.8.7

Grouped team cards, public-name discovery and membership requests, leadership takeover, simplified summary and team-level system statistics. Application-level access guards only; real row-level security remains outstanding. Do not use for confidential production data. See `26.3.01/docs/RELEASE-0.8.7.md`.

## 0.8.8

Tabbed home, modal profile and About, compact top navigation and automatic home return for meeting viewers. See `26.3.01/docs/RELEASE-0.8.8.md`. No schema change or RLS implementation.

## 0.8.9

Create-team dialog, aligned member controls, and Administrator editing of nonmember teams in Discover. See `26.3.01/docs/RELEASE-0.8.9.md`. No schema change.

## 0.9.0

Compact profile rows, Mina/Sök tabs, live overview, team statistics. See `26.3.01/docs/RELEASE-0.9.0.md`.

## 0.10.0

Typed native field persistence, related child records, no new JSON payloads, and an administrator-gated legacy data migration. See `26.3.01/docs/RELEASE-0.10.0.md` for limits and acceptance requirements.

## 0.10.1

Stable full-page scroll container, fixed navigation area, reset on route changes, icon-only About, completed-meeting native reporting records with administrator-triggered backfill. Live state remains event-based. See `26.3.01/docs/RELEASE-0.10.1.md`.
