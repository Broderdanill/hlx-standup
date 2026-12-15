# 0.10.44 – unified administration and locked settings

Clean native install. One Administrator-only shell menu with native tabs: Statistics, Question templates, Texts. Statistics and question templates retain their existing component implementations in separate embedded modes. Texts uses the native Record Grid and modal Record Editor. The question-template revision model is unchanged.

Opening an active profile’s settings keeps the settings route and shows a locked state and the other profiles of the same team. No configuration editor is exposed while the selected meeting is active. The existing save guards remain.

The known non-admin meeting start failure remains unresolved. No changes were made to process or record security. Client diagnostic logs now distinguish native submit errors from rejected or pending receipts and include the command key for correlation; do not retry an unconfirmed command.

Actual Helix tab rendering, process execution and settings save require sandbox acceptance.

Read-only diagnostics: from an installed SDK root run `python3 tools/diagnose-hlx-meeting-start.py --confirm-sandbox --profile ATLAS-DAILY`. The diagnostic prompts for admin and member credentials and compares the existing command and receipt without retrying it. It also works against 0.10.43.
