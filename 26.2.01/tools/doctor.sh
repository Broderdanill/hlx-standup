#!/usr/bin/env bash
source "$(dirname "${BASH_SOURCE[0]}")/common.sh" || exit 1
preflight
"${MAVEN[@]}" -version
info 'Doctor PASS'
