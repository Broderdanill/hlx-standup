# Helix Standup 0.10.21 — SDK 26.3.01

One smart application bundle `com.hlx.standup` with native definitions and UI code. Read the root README and `docs/SMART-APPLICATION.md` and `docs/RELEASE-0.10.21.md` before building.

```bash
bash test.sh --preflight
HS_UPGRADE=1 bash build.sh --all
```

For 26.3.01: `bash deploy.sh --all --upgrade --reactor`. No separate library is built.

See `docs/RELEASE-0.10.21.md` for server pilot expansion and acceptance; see `docs/RELEASE-0.10.16.md` for transport and polling changes.

Strict native RLS candidate: `HS_RLS_MODE=strict HS_UPGRADE=1 bash build.sh --all`. Manual import only in a disposable sandbox; non-admin access is read-only. See `docs/RELEASE-0.10.21.md`.
