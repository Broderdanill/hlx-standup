# Helix Standup 0.8.9 — SDK 26.2.01

See ../README.md. Same bundle identity as 0.8.7; use upgrade for existing Helix Standup. Application-owned native records and views use full names. The built-in BMC Modern Shell retains its system name.

First build: `HS_UPGRADE=0 bash build.sh --all`. First installation: `bash deploy.sh --all --first-deploy --reactor`. Later upgrades of these same bundle IDs: `bash deploy.sh --all --upgrade --reactor`.

See docs/RELEASE-0.8.9.md and docs/ACCEPTANCE.md.

**Sandbox only:** User directory requires mapping; server-side meeting RLS is not active. See `docs/RLS-DESIGN.md`.

See `docs/RELEASE-0.8.9.md` for create-team dialog, member row alignment, Administrator editing and server-security limitations.
