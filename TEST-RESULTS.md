# 0.10.69 — offline verification

- Both SDK trees: full `bash test.sh` passed (exit 0), including 21 package tests, 191 existing Team ACL checks and 37 new configuration command checks per SDK. The SDK calls use test doubles.
- Both SDK trees: strict TypeScript and native-seed runtime integration passed again after adding explicit create-profile and retirement routing assertions.
- Java checks simulate existing native parent ACL and directory rule dispatch. They do not prove actual Helix Security Label execution, Administrator task context, database rollback, or concurrent behavior.
- No real SDK build or deployment performed here. Live sandbox acceptance is required.
- User search remains dependent on native directory record permissions. Membership application approval remains administrator-only.
