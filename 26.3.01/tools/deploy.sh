#!/usr/bin/env bash
source "$(dirname "${BASH_SOURCE[0]}")/common.sh" || exit 1
selection=--all; mode=; built=no; reactor=no
for arg in "$@";do case "$arg" in --all|--library|--app) selection="$arg";; --first-deploy|--upgrade|--manual) [[ -z "$mode" ]] || fail 'Select one mode'; mode="$arg";; --built) built=yes;; --reactor) reactor=yes;; *) fail 'Usage: deploy.sh [--all|--library|--app] [--first-deploy|--upgrade|--manual] [--built] [--reactor]';; esac;done
[[ -n "$mode" ]] || fail 'Choose --first-deploy, --upgrade or --manual'
case "$selection" in --all) kinds=(library app);; --library) kinds=(library);; --app) kinds=(app);; esac
if [[ "$mode" == --first-deploy ]];then export HS_UPGRADE=0;elif [[ "$mode" == --upgrade ]];then export HS_UPGRADE=1; reactor=yes; [[ "$built" != yes ]] || fail 'Upgrade requires a fresh reactor build; omit --built';fi
RELEASE_DIR="$ROOT/release/$SDK_TARGET/$VERSION/$([[ "$HS_UPGRADE" == 1 ]] && echo upgrade || echo first-deploy)"
preflight
unset HELIX_PASSWORD
if [[ "$built" != yes ]];then bash "$ROOT/tools/build.sh" "$selection" || fail 'Build failed; no deploy performed';fi
# All-package deployments must pass full offline tests after the local SDK build.
# App-only deployments can run without a local library build, so run preflight only.
if [[ "$mode" != --manual ]]; then
 if [[ "$selection" == --app ]]; then
  bash "$ROOT/tools/test.sh" --preflight || fail 'Preflight tests failed; no deploy performed'
 else
  bash "$ROOT/tools/test.sh" || fail 'Full offline tests failed; no deploy performed'
 fi
fi
for kind in "${kinds[@]}";do
 p="$(project_path "$kind")"; bundle=com.hlx.standup; [[ "$kind" != library ]] || bundle+=.lib
 z="$p/package/target/$bundle-$VERSION.zip"; [[ -f "$z" ]] || fail "Package missing: $z"
 python3 "$ROOT/tools/configure-project.py" "$p" "$kind" "$VERSION" "$SDK_VERSION" || fail 'Wrong generated SDK project'
 python3 "$ROOT/tools/verify-package.py" "$z" "$kind" "$VERSION" || fail 'Package verification failed'
 python3 "$ROOT/tools/sync-release.py" "$z" "$RELEASE_DIR/$bundle-$VERSION.zip" || fail 'Release synchronization failed'
done
python3 "$ROOT/tools/release-checksums.py" "$RELEASE_DIR" "$VERSION" || exit 1
if [[ "$mode" == --manual ]];then info "No server changes. Package mode HS_UPGRADE=$HS_UPGRADE. Library first, then app in Workspace.";for kind in "${kinds[@]}";do bundle=com.hlx.standup; [[ "$kind" != library ]] || bundle+=.lib; ls -l "$RELEASE_DIR/$bundle-$VERSION.zip";done;exit 0;fi
if [[ "$HELIX_URL" != https://* && "$HELIX_URL" != http://ars.sandbox:8008 && "${HS_ALLOW_HTTP:-0}" != 1 ]];then fail 'HTTPS required (HS_ALLOW_HTTP=1 only for isolated sandbox)';fi
if [[ "$mode" == --upgrade ]];then
 printf 'Upgrade existing Helix Standup bundles at %s, user %s. SDK %s. Confirm server/database backup and no active meetings; selected bundles must already exist. Seed files omitted.\n' "$HELIX_URL" "$HELIX_USERNAME" "$SDK_TARGET"
else
 printf 'First installation only, target %s, user %s, SDK %s. Confirm selected bundles are absent.\n' "$HELIX_URL" "$HELIX_USERNAME" "$SDK_TARGET"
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
 # Reactor is the established upgrade path. Direct lifecycle execution uses the validated package for first install.
 if [[ "$reactor" == yes ]];then cmd=("${MAVEN[@]}" -B clean install -Pdeploy);else cmd=("${MAVEN[@]}" -B -f package/pom.xml -Pdeploy "com.bmc.arsys:rx-sdk-maven-plugin:$SDK_VERSION:deploy-package@server-deployment");fi
 (cd "$p" && set -o pipefail && "${cmd[@]}" 2>&1 | python3 "$ROOT/tools/redact-log.py" | tee "$log") || fail "$kind deployment failed; inspect $log and Workspace; no retry"
 grep -Eq 'Final Status:[[:space:]]*Deployed([[:space:]]|$)' "$log" || fail "$kind Maven exit was successful but deploy not confirmed; inspect Workspace before continuing"
 python3 "$ROOT/tools/verify-package.py" "$p/package/target/com.hlx.standup$([[ "$kind" == library ]] && echo .lib)-$VERSION.zip" "$kind" "$VERSION" || fail 'Post-deploy package verification failed'
 bundle=com.hlx.standup; [[ "$kind" != library ]] || bundle+=.lib
 python3 "$ROOT/tools/sync-release.py" "$p/package/target/$bundle-$VERSION.zip" "$RELEASE_DIR/$bundle-$VERSION.zip" || exit 1
 python3 "$ROOT/tools/release-checksums.py" "$RELEASE_DIR" "$VERSION" || exit 1
 info "Deployment confirmed: $kind"
done
info 'DEPLOY COMPLETE'
