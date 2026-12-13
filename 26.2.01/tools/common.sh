#!/usr/bin/env bash
# Source only from child scripts.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)" || exit 1
VERSION=0.10.34
# This directory is pinned to exactly one SDK. Reject an inherited wrong target.
SDK_TARGET="$(cat "$ROOT/config/sdk-target.txt")"
[[ -z "${HS_SDK_TARGET:-}" || "$HS_SDK_TARGET" == "$SDK_TARGET" ]] || {
 printf '[HS ERROR] This project targets %s, not %s. Use the matching SDK directory or unset HS_SDK_TARGET.\n' "$SDK_TARGET" "$HS_SDK_TARGET" >&2
 exit 1
}
case "$SDK_TARGET" in
 26.2.01) NODE_VERSION=22.23.2; DEFAULT_MAVEN_REPO="$HOME/.m2/hlx-standup-26.2.01";;
 26.3.01) NODE_VERSION=22.23.2; DEFAULT_MAVEN_REPO="$HOME/.m2/repository";;
 *) printf 'Unsupported SDK target: %s\n' "$SDK_TARGET" >&2; exit 1;;
esac
SDK_VERSION="$SDK_TARGET-SNAPSHOT"
export HS_SDK_TARGET="$SDK_TARGET"
export RX_SDK_HOME="${HS_SDK_HOME:-$HOME/bmc/sdk/com.bmc.arsys.rx.sdk-$SDK_TARGET}"
MAVEN_REPO="${HS_MAVEN_REPO:-$DEFAULT_MAVEN_REPO}"
export HS_UPGRADE="${HS_UPGRADE:-0}"
[[ "$HS_UPGRADE" == 0 || "$HS_UPGRADE" == 1 ]] || { echo "HS_UPGRADE must be 0 or 1" >&2; exit 1; }
export HS_RLS_MODE="${HS_RLS_MODE:-native}"
[[ "$HS_RLS_MODE" == legacy || "$HS_RLS_MODE" == strict || "$HS_RLS_MODE" == native ]] || { echo 'HS_RLS_MODE must be legacy, strict or native' >&2; exit 1; }
RLS_SUFFIX=""; case "$HS_RLS_MODE" in strict) RLS_SUFFIX=-strict-rls;; native) RLS_SUFFIX=-native-rls;; esac
RELEASE_DIR="$ROOT/release/$SDK_TARGET/$VERSION/$([[ "$HS_UPGRADE" == 1 ]] && echo upgrade || echo first-deploy)$RLS_SUFFIX"
# Keep SDK 26.2.01 isolated from 26.3.01.
MAVEN=(mvn)
if [[ "$SDK_TARGET" == 26.2.01 || -n "${HS_MAVEN_REPO:-}" ]]; then
 MAVEN+=("-Dmaven.repo.local=$MAVEN_REPO")
fi
# Optional, explicit override for SDKs declaring this Maven property.
if [[ -n "${HS_ASPECTJ_PLUGIN_VERSION:-}" ]]; then
 [[ "$HS_ASPECTJ_PLUGIN_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { printf '[HS ERROR] Invalid AspectJ plugin version\n' >&2; exit 1; }
 MAVEN+=("-Daspectj-maven-plugin.version=$HS_ASPECTJ_PLUGIN_VERSION")
 printf '[HS] Explicit AspectJ Maven plugin override: %s\n' "$HS_ASPECTJ_PLUGIN_VERSION"
fi
export HELIX_URL="${HELIX_URL:-http://ars.sandbox:8008}"
export HELIX_USERNAME="${HELIX_USERNAME:-dice}"
fail(){ printf '[HS ERROR] %s\n' "$*" >&2; exit 1; }
info(){ printf '[HS] %s\n' "$*"; }
activate(){
 if [[ "$(node -v 2>/dev/null)" != "v$NODE_VERSION" ]]; then
  export NVM_DIR="${NVM_DIR:-$HOME/.nvm}"
  [[ -s "$NVM_DIR/nvm.sh" ]] || fail "Node $NODE_VERSION missing; nvm not found"
  source "$NVM_DIR/nvm.sh" || fail 'Cannot load nvm'
  nvm use "$NODE_VERSION" || fail "Install Node $NODE_VERSION first"
 fi
}
preflight(){
 activate
 for cmd in java javac mvn node yarn python3 unzip zip; do command -v "$cmd" >/dev/null || fail "Missing $cmd"; done
 [[ "$(node -v)" == "v$NODE_VERSION" ]] || fail 'Node version mismatch'
 [[ "$(yarn -v)" == 1.22.22 ]] || fail 'Yarn must be 1.22.22'
 [[ -f "$RX_SDK_HOME/lib/pom.xml" ]] || fail "SDK missing: $RX_SDK_HOME"
 grep -Fxq "version.release=$SDK_TARGET" "$RX_SDK_HOME/version.properties" || fail "SDK must be $SDK_TARGET"
 local a="$MAVEN_REPO/com/bmc/arsys/rx-sdk-archetype-application/$SDK_VERSION"
 [[ -f "$a/rx-sdk-archetype-application-$SDK_VERSION.jar" && -f "$a/rx-sdk-archetype-application-$SDK_VERSION.pom" ]] || fail "SDK archetype not installed in $MAVEN_REPO; install matching SDK first"
 java -version 2>&1 | head -1 | grep -q '"17\.' || fail 'Java 17 required'
 info "Project=$ROOT; SDK=$RX_SDK_HOME; Maven repo=$MAVEN_REPO; Node=$(node -v); Yarn=$(yarn -v)"
 info "Deploy target=$HELIX_URL; user=$HELIX_USERNAME"
}
# Build trees are generated under a version-specific ignored directory, never copied from previous SDK builds.
project_path(){ [[ "$1" == app ]] || fail "Only the smart application is built"; printf '%s' "$ROOT/.sdk-build/$SDK_TARGET-$VERSION$RLS_SUFFIX/smart-app/standup"; }
credentials(){
 unset HELIX_PASSWORD
 [[ -t 0 || -r /dev/tty ]] || fail 'Deployment requires a terminal for password prompt'
 read -r -s -p "Helix password for $HELIX_USERNAME @ $HELIX_URL: " HELIX_PASSWORD </dev/tty || fail 'Password not read'
 printf '\n' >&2
 [[ -n "$HELIX_PASSWORD" ]] || fail 'Password cannot be empty'
 export HELIX_PASSWORD
}
