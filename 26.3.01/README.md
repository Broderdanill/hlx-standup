# HLX Standup 0.10.34 — SDK 26.3.01

**Default: full fresh native-RLS installation including data.** The app must be absent on the disposable test instance. Do not import this as an upgrade. No database or application is automatically removed by any script.

```bash
bash test.sh --preflight
bash build.sh --all
```

The full deployment ZIP is `release/26.3.01/0.10.34/first-deploy-native-rls/com.hlx.standup-0.10.34.zip`. SDK 26.3.01 may use `bash deploy.sh --all --first-deploy`; this asks for confirmation and credentials. SDK 26.2.01 is ZIP-only in the agreed workflow. Import manually if preferred. Existing accounts `test_user` and `test_user2` must be distinct ordinary users, not Administrators.

`app/definitions/db/record` contains the actual protected definitions; `app/definitions/db/rule` contains 19 rules (8 shared label rules + 2 parent lookup rules + 3 recalculation rules + 2 pilot + 4 directory/request rules). `app/legacy-definitions` is a reference tree used only for explicit legacy/offline compatibility and deterministic generation. It is not the default deployment. `python3 tools/stage-fresh-rls.py --check` checks the materialized tree. Do not regenerate casually: it replaces the actual definition tree from the reference and the seed generator.

After clean import, run `python3 tools/test-fresh-rls.py --confirm-sandbox --require-clean`. It checks actual ordinary records, not synthetic RLS probes. No migration or writes. See `docs/RELEASE-0.10.34.md` for current limitations and expected access.

## 0.10.28 — retained UI and security layout
Admin tabs, text editor defaults and reset, settings/history layout, question administration overlay. Shared native View (existing Standup Readers) and restricted Edit labels. Only Team name/description/avatar and Profile name/randomize/reorder receive Change. All membership, revision, owner and ACL fields stay protected. Membership requests, directory and avatar owner writes, ordinary meeting operations and live ACL lifecycle remain incomplete. The FLUX failure has an admin-only diagnostic, not a confirmed fix. Use the clean-install test, login check and `tools/diagnose-hlx-standup.py --confirm-sandbox --write-test` for real field changes and restore in an exclusive disposable sandbox.

## 0.10.34
Separate Public read-only Directory and ordinary native membership submission from 0.10.32 are retained. The 0.10.31 dashboard styling, header, Mina team and Sök team are restored. Directory uses original team cards; admin approves and denies in the original meeting settings independent of membership. Actual Helix decision flow remains to be verified. See `docs/RELEASE-0.10.34.md`.

After clean import, test creation of synthetic child rows with native inheritance:

```bash
python3 tools/test-native-inheritance.py --confirm-sandbox --write-tests
```

This creates and deletes uniquely keyed child rows under unreferenced revisions. No real parent revision or roster is changed. `python3 tools/diagnose-hlx-startup.py --confirm-sandbox` independently derives current membership and checks both live header ACL input and Java membership resolution. Its original fixture visibility assertions remain a seed baseline and may intentionally report deviations after changes.

Since 0.10.30 the package explicitly maps Profile Member Count (536871003) as NULL in all five demo rows. This preserves the inherited team roster semantics. Run the clean-install check before opening the application; do not merge over old test data. No automatic server deletion or migration.

## Native membership lifecycle (sandbox only)

After the clean seed check, run `python3 tools/test-membership-rls.py --confirm-sandbox --write-tests` with all other application views closed. It creates a separate HSQA team and deletes only records whose unique keys were verified. The script tests actual native reads, Change access, additions, removal from one/last meeting, history, and a synthetic post-write exception. Do not enable this on a live installation.

## Directory and membership request acceptance

`python3 tools/test-directory-join.py --confirm-sandbox --write-tests` (exclusive disposable sandbox). The 40 protected fixtures are accompanied by 9 directory records. Use `--acl-only` on `test-membership-rls.py` if ordinary accounts lack verified write permission.
