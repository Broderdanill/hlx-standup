# Helix Standup 0.10.56 — process definition correction candidate

- Fixes the confirmed invalid parentheses in `Helix Standup Start Direct Meeting Sandbox`. Its GUID and Start Process action reference are unchanged. The generator validates the final Rule and Process names against the permitted ASCII subset (letters, digits, spaces, dash, underscore).
- Legacy admitted command DTO: replace numeric JavaBean property names with descriptive `field…` names and update every fixed-target process mapping to the same property. Getter return types and field IDs are unchanged. This is a candidate correction for the red Input Map values, not yet validated by the actual Helix designer.
- Direct Meeting input expressions, loop configuration, permissions, native writes and UI behavior are unchanged (except displayed release version). No new elevated execution; existing legacy administrator tasks remain as in 0.10.55. No change to RLS or seed data.
- The cause of the runtime Preparing failure is not yet proven. The server previously imported the process despite the invalid name. No change to the snapshot HTTP exception behavior or the existing UI start button.

## Sandbox acceptance
Use a clean deployment, inspect both processes' Validation Issues and the legacy Create Meeting Participant Input Map. Then run the tests from the SDK folder:

```bash
cd /mnt/storage_disk/projects/git/hlx-standup/26.3.01
python3 -u tools/test-direct-meeting-start.py --confirm-sandbox --profile NOVA-DAILY 2>&1 | tee ~/Downloads/hlx-standup-0.10.56-meeting.log
python3 -u tools/test-fresh-rls.py --confirm-sandbox 2>&1 | tee ~/Downloads/hlx-standup-0.10.56-rls.log
```

Run the clean-inventory RLS test with `--require-clean` BEFORE creating test meetings if it is desired; after meeting creation omit that flag. Inspect process/rule runtime logs if still Preparing. Do not retry or remove candidate data automatically. Actual SDK build, import and execution must be verified in the sandbox.
