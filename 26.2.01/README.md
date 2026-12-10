# Helix Standup 0.10.1 — SDK 26.2.01

Native meeting reporting sandbox candidate. **Read [release/migration guide](docs/RELEASE-0.10.1.md) and root README before deployment.** Existing data require a backup and maintenance window. Both bundles must be upgraded together. No RLS, direct Meeting master state or verified native process implementation yet. Completed-meeting reporting records are built through the administrator maintenance action.

```bash
bash test.sh --preflight
HS_UPGRADE=1 bash build.sh --all
```

For 26.3.01 sandbox deploy, `bash deploy.sh --all --upgrade --reactor`. No Git commands are run.
