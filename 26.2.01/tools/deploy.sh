#!/usr/bin/env bash
source "$(dirname "${BASH_SOURCE[0]}")/common.sh" || exit 1
selection=--all; mode=; built=no; reactor=yes
for arg in "$@";do case "$arg" in --all|--app) selection="$arg";; --first-deploy|--upgrade|--manual) [[ -z "$mode" ]] || fail 'Select one mode'; mode="$arg";; --built) built=yes;; --reactor) reactor=yes;; *) fail 'Usage: deploy.sh [--all|--app] [--first-deploy|--upgrade|--manual] [--built] [--reactor]';; esac;done
[[ -n "$mode" ]] || fail 'Choose --first-deploy, --upgrade or --manual'
kinds=(app)
if [[ "$mode" == --first-deploy ]];then export HS_UPGRADE=0;elif [[ "$mode" == --upgrade ]];then export HS_UPGRADE=1; reactor=yes; [[ "$built" != yes ]] || fail 'Upgrade requires a fresh reactor build; omit --built';fi
RELEASE_DIR="$ROOT/release/$SDK_TARGET/$VERSION/$([[ "$HS_UPGRADE" == 1 ]] && echo upgrade || echo first-deploy)$RLS_SUFFIX"
[[ "$HS_RLS_MODE" != strict || "$HS_UPGRADE" == 1 ]] || fail "Strict RLS is upgrade-only; use native mode for full install"
# Manual build/import only for strict RLS: avoid accidental loss of normal access.
[[ "$HS_RLS_MODE" == legacy || "$mode" == --manual || ( "$HS_RLS_MODE" == native && "$mode" == --first-deploy ) ]] || fail "Strict RLS requires reviewed manual import in sandbox maintenance; use --manual"
[[ "$HS_RLS_MODE" != legacy || "$mode" == --manual ]] || fail 'Legacy deployment disabled: use default native full install (legacy build available for reference only)' 
preflight
python3 "$ROOT/tools/check-associations.py" || fail 'Association preflight failed; no deploy performed'
[[ "$HS_RLS_MODE" != legacy ]] || info "Legacy permissions: ordinary records are NOT RLS-protected. Never import over strict RLS."
unset HELIX_PASSWORD
if [[ "$built" != yes ]];then bash "$ROOT/tools/build.sh" "$selection" || fail 'Build failed; no deploy performed';fi
# All-package deployments must pass full offline tests after the local SDK build.
# App-only deployments can run without a local library build, so run preflight only.
if [[ "$mode" != --manual ]]; then
 bash "$ROOT/tools/test.sh" || fail 'Full offline tests failed; no deploy performed'
fi
for kind in "${kinds[@]}";do
 p="$(project_path "$kind")"; bundle=com.hlx.standup; [[ "$kind" != library ]] || bundle+=.lib
 z="$p/package/target/$bundle-$VERSION.zip"; [[ -f "$z" ]] || fail "Package missing: $z"
 python3 "$ROOT/tools/configure-project.py" "$p" "$kind" "$VERSION" "$SDK_VERSION" || fail 'Wrong generated SDK project'
 python3 "$ROOT/tools/verify-package.py" "$z" "$kind" "$VERSION" || fail 'Package verification failed'
 python3 "$ROOT/tools/sync-release.py" "$z" "$RELEASE_DIR/$bundle-$VERSION.zip" || fail 'Release synchronization failed'
done
python3 "$ROOT/tools/release-checksums.py" "$RELEASE_DIR" "$VERSION" || exit 1
if [[ "$mode" == --manual ]];then info "No server changes. Package mode HS_UPGRADE=$HS_UPGRADE. Import the single application in Workspace.";for kind in "${kinds[@]}";do bundle=com.hlx.standup; [[ "$kind" != library ]] || bundle+=.lib; ls -l "$RELEASE_DIR/$bundle-$VERSION.zip";done;exit 0;fi
if [[ "$HELIX_URL" != https://* && "$HELIX_URL" != http://ars.sandbox:8008 && "${HS_ALLOW_HTTP:-0}" != 1 ]];then fail 'HTTPS required (HS_ALLOW_HTTP=1 only for isolated sandbox)';fi
if [[ "$mode" == --upgrade ]];then
 printf 'Upgrade existing Helix Standup application at %s, user %s. SDK %s. Confirm server/database backup and no active meetings; the application must already exist. Seed files omitted.\n' "$HELIX_URL" "$HELIX_USERNAME" "$SDK_TARGET"
else
 printf 'First installation only, target %s, user %s, SDK %s. Confirm the application AND all previous Standup record data are absent, all app browser tabs closed, and target is a disposable sandbox. Native demo accounts test_user and test_user2 must exist.\n' "$HELIX_URL" "$HELIX_USERNAME" "$SDK_TARGET"
fi
read -r -p 'Type YES: ' ok </dev/tty || exit 1
[[ "$ok" == YES ]] || fail 'Cancelled'
python3 "$ROOT/tools/redact-log.py" --self-test || fail 'Log redaction preflight failed; no deployment started'
credentials
trap 'unset HELIX_PASSWORD' EXIT
umask 077
mkdir -p "$ROOT/diagnostics" || exit 1
for kind in "${kinds[@]}";do
 p="$(project_path "$kind")"; log="$ROOT/diagnostics/$(date +%Y%m%d-%H%M%S)-$$-$kind.log"
 # Reactor is the default for fresh install and upgrade; direct goal was not confirmed by SDK.
 if [[ "$reactor" == yes ]];then cmd=("${MAVEN[@]}" -B clean install -Pdeploy);else cmd=("${MAVEN[@]}" -B -f package/pom.xml -Pdeploy "com.bmc.arsys:rx-sdk-maven-plugin:$SDK_VERSION:deploy-package@server-deployment");fi
 (cd "$p" && set -o pipefail && "${cmd[@]}" 2>&1 | python3 "$ROOT/tools/redact-log.py" | tee "$log") || fail "$kind deployment failed; inspect $log and Workspace; no retry"
 grep -Eq 'Final Status:[[:space:]]*Deployed([[:space:]]|$)' "$log" || fail "$kind Maven exit was successful but deploy not confirmed; inspect Workspace before continuing"
 node "$ROOT/tools/check-component-manifest.mjs" "$p/bundle/src/main/webapp" || fail 'App component registration missing'
 python3 "$ROOT/tools/verify-package.py" "$p/package/target/com.hlx.standup$([[ "$kind" == library ]] && echo .lib)-$VERSION.zip" "$kind" "$VERSION" || fail 'Post-deploy package verification failed'
 bundle=com.hlx.standup; [[ "$kind" != library ]] || bundle+=.lib
 python3 "$ROOT/tools/sync-release.py" "$p/package/target/$bundle-$VERSION.zip" "$RELEASE_DIR/$bundle-$VERSION.zip" || exit 1
 python3 "$ROOT/tools/release-checksums.py" "$RELEASE_DIR" "$VERSION" || exit 1
 info "Deployment confirmed: $kind"
done
info 'DEPLOY COMPLETE'
