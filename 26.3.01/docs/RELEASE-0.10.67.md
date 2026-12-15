# 0.10.67 — navigation, lists, native template administration and retirement

- Ordinary users store the personal selection locally per actor; admin behavior retained. No permission expansion for Personal Selection.
- Private/public team pages use server-side name order with record ID tie-breaker, preserving previously displayed order when loading more. Private scope still reloads an expanded prefix; concurrent catalog changes can affect offsets.
- Native template record grid and native create/edit views; admin-only validation. Template question text is a native multiline field, legacy children remain readable. Actual meeting snapshots retain individual Meeting Question records.
- Logical team/profile retirement sets Enabled=N. Current membership and idle state validated on server; retain at least one enabled profile when removing a single profile. Historical data is not deleted. Native ACL/directory workflows retained; live acceptance pending.
- App notifications use a dismissible toast stack; confirmation dialogs, fatal startup and platform-owned notices retained. Scrollbar gutter adjusted without changing overall design.
- Fresh installation only. No automatic server deletion. Both SDK sources use same implementation. No live Helix build or acceptance performed; full membership administration and legacy diagnostic cleanup remain unfinished.
