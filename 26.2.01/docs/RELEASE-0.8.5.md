# Helix Standup 0.8.5

- Member-scoped home list (client filter, **not server RLS**), attendance selection and inactive members, settings locked during active meeting.
- Previous speaker, two-second navigation lock, retained per-person duration, help flags, simplified meeting view, selectable history, dark mode and About.
- Avatar stored as bounded JPEG data URI (96×96, maximum 16,384 characters); avatars in snapshots preserve historical appearance.
- Neutral total elapsed clock until last speaker/early end; no timer options, colour warnings or sound. Legacy timing fields remain for replay compatibility; old timer modes are ignored by runtime.
- New Helix Standup Text record and Helix Standup Administration view for configurable UI labels and usage statistics. Administration uses native Administrator group (ID 1) definitions; real non-admin API and view access tests are mandatory. Text overrides cover literal translation keys registered by the library, not every system/error/custom content string.
- Upgrade same bundle IDs. Existing records/GUIDs and seeds retained. New definitions added; no seed data for text overrides. No private meeting access enforcement; sandbox only.
- Previous speaker resets the active interval, preserving accumulated speaking time. Individual timings remain for summary/statistics.

Existing sample participants without a Login Name do not become members of the logged-in user’s home list automatically. Create a team or link real accounts to test membership. Statistics currently cover enabled teams/profiles and completed meetings accessible through native record permissions; archived teams are omitted. Text updates load on next view reload.
