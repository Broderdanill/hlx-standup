# 0.10.20 — RLS pilot authorization diagnostic

Based on 0.10.19. All definitions and seed data unchanged. Default build remains legacy, not production RLS. Strict mode is still only a read-only sandbox candidate. See RELEASE-0.10.19.md for migration restrictions.

- Native administrator check no longer requires a JAX-RS Principal on endpoints that do not need an actor. All original Administrator annotations remain. No server-group flag changed without evidence it is required. Membership and meeting-command mutations still fail closed if the Principal is unavailable.
- Authenticated `GET /api/com.hlx.standup/server-access/context` returns release, native admin flag and context/principal presence only. No account identity, tokens or records.
- Synthetic probe read uses ValidUser and native RecordService in caller context. Effective security must be proved with both negative and positive controls. No production data is read by this endpoint.
- RLS acceptance script uses separate RX cookie sessions, verifies each caller's native admin status, checks the admin audit endpoint before negative controls, recognizes only the specific wrapped 8790/403 denial (not arbitrary 500), and prints appendedText with redaction. Sessions expire according to server policy; no unverified logout API used.
- No native identity API was confirmed in the supplied SDK dump. Actor-dependent functionality remains unchanged. No production RLS activation or server-motor cutover.

Deploy normal upgrade in sandbox; run tools/test-rls-pilot.py --admin dice --member test_user --outsider test_user2 --confirm-sandbox. Do not grant admin to test users. If context fails, investigate Helix authorization/transaction interception and server logs. If principalPresent is false, membership and meeting command pilot require a confirmed native identity API before enabling them.
