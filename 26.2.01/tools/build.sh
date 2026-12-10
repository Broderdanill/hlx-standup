#!/usr/bin/env bash
source "$(dirname "${BASH_SOURCE[0]}")/common.sh" || exit 1
case "${1:---all}" in --all|--app) kinds=(app);; *) fail 'Usage: build.sh [--all|--app] (single smart application)';; esac
preflight
mkdir -p "$RELEASE_DIR" || exit 1
# Environment references in generated POMs; build normally requires no server access.
export HELIX_PASSWORD="${HELIX_PASSWORD:-}"
for kind in "${kinds[@]}"; do
 p="$(project_path "$kind")"; parent="$(dirname "$p")"
 group=com.hlx; artifact=standup; name='Helix Standup'; isapp=true; skip=false
 if [[ ! -f "$p/pom.xml" ]];then
  [[ ! -e "$p" ]] || fail "Incomplete SDK tree: $p (rename it before retry)"
  mkdir -p "$parent" || exit 1
  (cd "$parent" && "${MAVEN[@]}" -B org.apache.maven.plugins:maven-archetype-plugin:3.4.1:generate \
   -DarchetypeGroupId=com.bmc.arsys -DarchetypeArtifactId=rx-sdk-archetype-application "-DarchetypeVersion=$SDK_VERSION" -DarchetypeCatalog=local \
   "-DgroupId=$group" "-DartifactId=$artifact" "-Dversion=$VERSION" "-Dpackage=$group.$artifact" "-Dname=$name" "-DisApplication=$isapp" "-DskipUICodeGeneration=$skip" -DinteractiveMode=false) || fail 'Archetype generation failed'
 fi
 python3 "$ROOT/tools/configure-project.py" "$p" "$kind" "$VERSION" "$SDK_VERSION" || fail 'SDK identity/dependency check failed'
 python3 "$ROOT/tools/ensure-sdk-helix-auth.py" "$p/pom.xml" || exit 1
 python3 "$ROOT/tools/pin-aspectj.py" "$p" || exit 1
 if [[ "$SDK_TARGET" == 26.2.01 ]];then python3 "$ROOT/tools/pin-jest-dom.py" "$p" "$kind" || exit 1;fi
  web="$p/bundle/src/main/webapp"
  # Reuse an existing same-SDK dependency lock, never one from the other SDK.
  if [[ ! -e "$web/yarn.lock" ]];then
   for prior in 0.7.1 0.7.0 0.6.0;do
    for base in "$ROOT" "$ROOT/..";do
     candidate="$base/.sdk-build/$SDK_TARGET-$prior/library/lib/bundle/src/main/webapp/yarn.lock"
     if [[ -s "$candidate" && ! -L "$candidate" ]];then cp "$candidate" "$web/yarn.lock" || exit 1;info 'Reused same-SDK yarn.lock';break 2;fi
    done
   done
  fi
  # Bootstrap with selected SDK.
  if ! find "$web/libs" -mindepth 4 -maxdepth 4 -name '*.module.ts' -print -quit 2>/dev/null | grep -q .;then
   (cd "$p" && "${MAVEN[@]}" -B clean install) || fail 'SDK frontend bootstrap failed'
  fi
  node "$ROOT/tools/sync-sdk.mjs" "$p" || fail 'Component sync failed'
  node "$ROOT/tools/check-angular-template.mjs" "$web" --if-available || fail 'Angular template syntax check failed'
  dest="$p/package/src/main/definitions"
  mkdir -p "$dest" || exit 1
  cp -a "$ROOT/app/definitions/." "$dest/" || fail 'App definition staging failed'
  python3 "$ROOT/tools/configure-view-mapping.py" "$dest" || fail 'User mapping staging failed'
  if [[ "$HS_UPGRADE" == 1 ]];then
   find "$dest/db/record" -type f \( -name '*.data' -o -name '*.options' \) -delete || fail 'Could not omit demo seed files'
   info 'Upgrade package: seed files omitted'
  fi

 (cd "$p" && "${MAVEN[@]}" -B clean install) || fail "$kind Maven build failed"
 node "$ROOT/tools/check-angular-template.mjs" "$web" || fail 'Angular template syntax check failed; no release produced'
 node "$ROOT/tools/check-component-manifest.mjs" "$web" || fail 'App component registration missing'
 bundle="$group.$artifact"; zipfile="$p/package/target/$bundle-$VERSION.zip"
 [[ -f "$zipfile" ]] || fail "Expected SDK archive missing: $zipfile"
 python3 "$ROOT/tools/verify-package.py" "$zipfile" "$kind" "$VERSION" || fail 'Package content check failed'
 python3 "$ROOT/tools/sync-release.py" "$zipfile" "$RELEASE_DIR/$bundle-$VERSION.zip" || exit 1
 info "Built $RELEASE_DIR/$bundle-$VERSION.zip"
done
python3 "$ROOT/tools/release-checksums.py" "$RELEASE_DIR" "$VERSION" || exit 1
info 'BUILD COMPLETE (no deployment)'
