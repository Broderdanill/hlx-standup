# Helix Standup 0.8.3 — SDK 26.3.01

See ../README.md. New bundle identity; first deployment is required, not an upgrade from the previous project. Application-owned native records and views use full names. The built-in BMC Modern Shell retains its system name.

First build: `HS_UPGRADE=0 bash build.sh --all`. First installation: `bash deploy.sh --all --first-deploy --reactor`. Later upgrades of these same bundle IDs: `bash deploy.sh --all --upgrade --reactor`.

See docs/RELEASE-0.8.3.md and docs/ACCEPTANCE.md.

**Sandbox only:** User directory requires mapping; server-side meeting RLS is not active. See `docs/RLS-DESIGN.md`.
