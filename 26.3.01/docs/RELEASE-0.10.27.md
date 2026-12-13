# 0.10.27 – targeted demo data correction

0.10.26 live diagnostics: Atlas/Orion rosters returned nonempty guest login values, duplicate logins and failed closed. Nova returned an unexpected reader union. Source inspection confirms missing XML elements for unlinked guests and mismatched mapping/row order of ACL and member login. Explicit xsi:nil and mapping-order serialization correct these source defects. Whether these defects caused the observed live values must be checked after import (or using the standalone read-only check on 0.10.26). Do not relax duplicate detection or grant from guest placeholders.

Fresh install with all 40 seed rows, unchanged native permissions and rules. Reactor deployment default. Bundled access and roster checks, plus exact per-row login diagnostics. No migration or server deletion.

Known limitations unchanged: public team/meeting directory, avatar and application writes, ordinary member Change permissions, ACL lifecycle and historical fixtures remain open. No production readiness. SDK build/import and live validation require the target environment.
