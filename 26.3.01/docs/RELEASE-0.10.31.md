# 0.10.31 — native membership lifecycle candidate

Baseline: 0.10.30 clean seed installation and native read protection verified in the target sandbox; the ATLAS hotfix detected two current readers but only one persisted ACL reader.

## Implementation

* Three native Rules, order 470, Team/Profile ON_UPDATE on revision, enabled and relevant roster count changes, and Profile ON_CREATE for explicit rosters. Clean ON_IMPORT fixtures are unchanged. Existing View/Edit rules own actual Security Label assignment/revocation; explicit null transitions added to update qualifications.
* `TeamAclService` is a registered BMC Service Action, not a REST endpoint. The exact action annotation package and `$ENTRY$` input contract follow the Data Connector reference supplied by the user. It calculates a prospective union from current active profile revisions, validates complete native rosters and account names, constructs a bounded write plan and updates only changed protected ACL inputs. The parent is updated through the transaction entry and the native output map. Old roster revisions are cleared; related current data and history (including soft-deleted profile history) follow the current team union. Applicants retain their own read access only if the login matches the native submitter. Personal and global records are not modified.
* `@RxInstanceTransactional` requests rollback; no cross-server locking or real transaction behavior is proven. Admin-only native context; no runAsUser, no ACL values from Angular. Standard normal-user create/revision permissions remain restricted. Scope: disposable sandbox, one membership writer, 100 profiles, 200 readers, at most 5,000 planned rows per update. No standalone Process Definitions in this version. No migration or automated server deletion. Physically deleted profiles and legacy malformed relations are outside supported clean-install data model.
* Expanded profile child lookup to Profile Question and Profile Inactive Member. Includes the 0.10.30 inheritance-test hotfix.

## Verification

`tools/test-membership-rls.py --confirm-sandbox --write-tests` performs native REST/DataPage tests against disposable HSQA records, with no supplied ACL. Checks positive and negative access for two ordinary users, actual name modification, both meeting membership scenarios and prior history, invalid roster rejection and synthetic post-write fault. The exception marker is required to certify the fault was reached; readback alone is not proof. Synthetic fault hook is restricted to HSQA UUID keys and exact name; remove before production. Clean-install tests remain read-only.

Offline SDK-shape tests exercise policy, package registration and Java source compilation against mocks. They do not prove actual SDK compilation, action resolution, Rule execution, RLS label persistence or cross-record rollback. All of these require server acceptance. No new public directories, ordinary submissions, self-managed avatar or membership approval flow are enabled yet.

BMC references: supplied Data Connector 26.3.01 export `Set Target DB Type` and corresponding JAR annotation metadata; BMC 26.2 documentation `Creating a custom service in Java`.
