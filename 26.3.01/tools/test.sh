#!/usr/bin/env bash
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)" || exit 1
case "${1:-}" in
  '') mode=full;;
  --preflight) mode=preflight;;
  *) echo 'Usage: test.sh [--preflight]' >&2; exit 2;;
esac
[[ "$#" -le 1 ]] || { echo 'Usage: test.sh [--preflight]' >&2; exit 2; }
for f in "$ROOT"/*.sh "$ROOT"/tools/*.sh;do bash -n "$f" || exit 1;done
python3 "$ROOT/tools/check-associations.py" || exit 1
python3 "$ROOT/tests/test_definitions.py" || exit 1
python3 "$ROOT/tests/test_design_lock.py" || exit 1
python3 "$ROOT/tests/test_upgrade.py" || exit 1
python3 "$ROOT/tests/test_aspectj_config.py" || exit 1
python3 "$ROOT/tests/test_archive_stage.py" || exit 1
python3 "$ROOT/tests/test_rls_stage.py" || exit 1
python3 "$ROOT/tests/test_policy_preview.py" || exit 1
python3 "$ROOT/tests/test_auth_diagnostic.py" || exit 1
python3 "$ROOT/tests/test_native_rules.py" || exit 1
python3 "$ROOT/tests/test_native_stage.py" || exit 1
python3 "$ROOT/tests/test_fresh_rls.py" || exit 1
python3 "$ROOT/tests/test_direct_native_start.py" || exit 1
python3 "$ROOT/tests/test_native_text_admin.py" || exit 1
python3 "$ROOT/tests/test_startup_acl.py" || exit 1
python3 "$ROOT/tests/test_team_acl.py" || exit 1
python3 "$ROOT/tests/test_directory.py" || exit 1
python3 "$ROOT/tests/test_team_bootstrap.py" || exit 1
python3 "$ROOT/tests/test_server_admission.py" || exit 1
python3 "$ROOT/tests/test_configuration_command.py" || exit 1
python3 "$ROOT/tools/redact-log.py" --self-test || exit 1
if [[ "$mode" == preflight ]]; then
 echo '[HS] Preflight tests PASS (Python/package/shell checks only; TypeScript tests not run)'
 exit 0
fi
RLS_TEST_SUFFIX=""; case "${HS_RLS_MODE:-native}" in strict) RLS_TEST_SUFFIX=-strict-rls;; native) RLS_TEST_SUFFIX=-native-rls;; esac
TSC="$ROOT/.sdk-build/$(cat "$ROOT/config/sdk-target.txt")-0.10.69${RLS_TEST_SUFFIX}/smart-app/standup/bundle/src/main/webapp/node_modules/.bin/tsc"
if [[ ! -x "$TSC" ]];then TSC="$(command -v tsc)";fi
[[ -n "$TSC" && -x "$TSC" ]] || {
 echo '[HS ERROR] TypeScript compiler missing. Run bash build.sh --all first, then bash test.sh.' >&2
 echo '[HS ERROR] For pre-build checks only, use bash test.sh --preflight.' >&2
 exit 1
}
echo "[HS] TypeScript compiler: $TSC"
"$TSC" --version || exit 1
TMP="$(mktemp -d)" || exit 1
trap 'rm -rf -- "$TMP"' EXIT
mapfile -d '' sources < <(find "$ROOT/app/src" -name '*.ts' -print0)
"$TSC" --strict --target ES2022 --module commonjs --lib ES2022,DOM --experimentalDecorators --rootDir "$ROOT/app/src" --outDir "$TMP" "$ROOT/tests/sdk-shape-stubs.d.ts" "${sources[@]}" || exit 1
node "$ROOT/tests/core.test.cjs" "$TMP" || exit 1
node "$ROOT/tests/runtime.test.cjs" "$TMP" "$ROOT" || exit 1
HS_NATIVE_SEEDS=1 node "$ROOT/tests/runtime.test.cjs" "$TMP" "$ROOT" || exit 1
node "$ROOT/tests/server-pilot-client.test.cjs" "$TMP" || exit 1
bash "$ROOT/tools/test-server.sh" || exit 1
echo '[HS] Offline tests complete (SDK shape mocks; not a Helix build)'
