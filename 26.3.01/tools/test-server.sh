#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
javac --release 17 -d "$TMP" "$ROOT/app/server/com/hlx/standup/server/NativeIdentity.java" "$ROOT/tests/java/com/hlx/standup/server/NativeIdentityTest.java" "$ROOT/app/server/com/hlx/standup/server/MeetingMachine.java" "$ROOT/tests/java/com/hlx/standup/server/MeetingMachineTest.java" "$ROOT/app/server/com/hlx/standup/server/RosterAccess.java" "$ROOT/tests/java/com/hlx/standup/server/RosterAccessTest.java"
java -cp "$TMP" com.hlx.standup.server.MeetingMachineTest
java -cp "$TMP" com.hlx.standup.server.RosterAccessTest
java -cp "$TMP" com.hlx.standup.server.NativeIdentityTest
python3 "$ROOT/tests/test_server_sync.py"
