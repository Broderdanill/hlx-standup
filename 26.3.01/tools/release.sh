#!/usr/bin/env bash
source "$(dirname "${BASH_SOURCE[0]}")/common.sh" || exit 1
for kind in library app;do
 p="$(project_path "$kind")"; bundle=com.hlx.standup; [[ "$kind" != library ]] || bundle+=.lib
 z="$p/package/target/$bundle-$VERSION.zip"; [[ -f "$z" ]] || fail "Missing build: $z"
 python3 "$ROOT/tools/verify-package.py" "$z" "$kind" "$VERSION" || exit 1
 mkdir -p "$RELEASE_DIR" || exit 1
 python3 "$ROOT/tools/sync-release.py" "$z" "$RELEASE_DIR/$bundle-$VERSION.zip" || exit 1
done
python3 "$ROOT/tools/release-checksums.py" "$RELEASE_DIR" "$VERSION"
