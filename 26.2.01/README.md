# Helix Standup 0.10.15 — SDK 26.2.01

One smart application bundle `com.hlx.standup` with native definitions and UI code. Read the root README and `docs/SMART-APPLICATION.md` and `docs/RELEASE-0.10.15.md` before building.

```bash
bash test.sh --preflight
HS_UPGRADE=1 bash build.sh --all
```

For 26.3.01: `bash deploy.sh --all --upgrade --reactor`. No separate library is built.
