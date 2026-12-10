> **0.10.1:** Read [RELEASE-0.10.1.md](RELEASE-0.10.1.md) for completed-meeting reporting and scroll acceptance.

> **0.10.0:** Before using these historical acceptance steps, run the real-server checks and migration safety steps in [RELEASE-0.10.0.md](RELEASE-0.10.0.md).

# Sandbox acceptance checklist — 0.8.4

1. Run `tools/doctor.sh`, build both, confirm package manifest and app dependency. Install library first, then app. Workspace should list library and application separately. Check that Helix Standup Meeting is present in the View Designer palette, and native Settings gear still opens.
2. Verify native records: 4 teams, 4 templates, 5 profiles, zero events before start. View `Helix Standup Dashboard` opens. Select Atlas; two profiles appear. Other teams use their expected timers and templates. Change member roster, switch to second Atlas profile, and verify the new roster is shared.
3. Select Orion; uncheck a person for this meeting only. Start as actual Helix test account A. Check roster omission and randomized queue. End and restart several times; test that all selected speakers occur once. A random permutation may repeat by chance.
4. In another tab/session, select the exact same team/profile logged in as a different Helix test account B. Within successful poll interval see the same active speaker. Pause, resume, advance, reorder via drag/drop and arrows, move active to end, mark a waiting participant absent and return them, add a late guest. Verify state converges. A missing/unresolved currentUser property blocks mutations. Transfer leadership to B and verify A loses the client control UI. Test two rapid concurrent Next requests using the same identity in two tabs; expected one advance from that revision.
5. Test timer modes up, down, color-only, off. For Atlas expect warning at 90 s and red at 120 s, with no forced change. Pause excludes paused time. Client clocks should be synchronized.
6. Add two topics at once from two clients. Verify both persist. Use Needs help to mark current speaker; create explicit blocker and follow-up with text and participant names. Finish, open history, resolve a topic, reload and verify resolution persists.
7. Modify team roster and profile prompts in settings during an active meeting. Existing meeting snapshot remains unchanged; next start reflects new prompts. Create an additional team, profile and template. Verify other teams' settings remain unchanged. Check native records in Manage Data.
8. Reload active meeting and open presentation mode. Check mobile width and Helix light/dark. Verify app settings and library palette still work. Switch to another profile: do not see other profile's event stream.
9. Simulate disconnected network, verify Offline status and no UI write; reconnect and verify next poll restores current meeting. No retries of unconfirmed writes without refresh.
10. Before allowing non-admin accounts, implement/review a restricted test role's record and field permissions and verify both clients have access. The evaluated login and client role checks are not server-enforced permissions. Do not treat this acceptance checklist as security certification.

## Evidence to send if a deployment fails

- Output of `bash tools/doctor.sh` and last relevant lines of build or deploy log (redact passwords, cookies and tokens).
- Workspace status for both bundles, import error, and browser console/network error for the record/datapage call (redacted).
- Which acceptance step failed, whether logged in as admin or test user.

## 0.2.0 regression checklist

- Before upgrade record counts (Team, Template, Profile, Event) and export configuration. After upgrade compare counts and historic sessions. Test only after backup.
- Select Nova, Atlas and Flux repeatedly. Context button, title, roster, prompts and timer must agree. Reload: chosen team/profile restored for the current Helix user. Switch profiles; no data from other profile appears.
- Change Helix theme (not OS theme); verify text, focus, controls and timer in both themes. No dark rectangle on light host. Check desktop and narrow widths.
- During a live two-tab meeting type a follow-up, wait several polls and change active speaker from other tab. Input, selected speaker, scroll and focus should remain stable; no lost text. Drag reorder across a poll. Double next must advance once.
- Open queue editor, add guest, mark absent and return. Test controls during busy/offline. Reconnect. End early only after explicit confirmation. Finish all speakers and end; summary opens in history. Resolve and show completed topics.
- Modify a question draft then try changing team; selector disabled until save/cancel. Save and reload; change team while on Settings; preview must match selected template. Verify custom questions are snapshotted.
- Check presenter has no mutation controls; unresolved currentUser read-only. These are UI guardrails, not real authorization.

## 0.3.0 UI regression checklist

- From the 0.2.0 screenshot scenario, start Atlas on a 1366×768 or 1649×928 display at normal browser zoom. Next speaker, pause and help should remain immediately under the speaker/timer and above the questions; verify no page scroll is needed to advance a speaker in the normal view. Verify native Helix actual host padding, zoom and light/dark themes.
- Verify 30+ waiting participants, drag/drop and keyboard arrow reorder in edit mode; queue scrolling must not hide the primary actions. Verify narrow windows and mobile focus-first visual layout. Verify presentation remains read-only and close restores meeting view.
- Verify time modes, warning and overtime, pause and resume, and quick help. Move speaker to end is under Meeting options, not removed.
- Mark a waiting participant absent. Progress counts that participant as handled; spoken count excludes them. Return participant and verify count updates. Finish all speakers: phase Ready to end. Early end summary should show remaining waiting participants. Verify that post-meeting topic resolution still works.
- Confirm current configuration and existing history persist after upgrade. Repeat two-client regression checklist above.

## 0.4.0 identity and team chooser

- End any old demo-led sessions BEFORE upgrading. Verify Helix Standup Dashboard no longer contains currentUser and that the runtime service returns the actual authenticated login. Verify no expression error on load; no writes when the runtime identity is missing. No text input for actor. Start a session and inspect the new event payload actor and Created By; both should be the actual login. If the keyword fails to resolve, actions must remain disabled.
- Select Nova, close browser, log in again as the same account on another browser. Verify Nova and profile restore without cache. Select a different team as another account; verify independent preferences. Check Helix Standup Event category PREFERENCE with matching Created By, and that history contains only actual meetings.
- Open context button, search, select another team, switch standup, Escape closes. No permanent selects. Test mobile/dark, actual Helix clipping/stacking. Create team: unique name, logged-in first member, Standard daily standup, settings opens. Reload and verify newly created team is remembered.
- Test with intended restricted role; if preference cannot be persisted a warning is shown and local fallback may be used. Verify actual record permissions; do not grant Public write access. Existing display-name roster entries do not map to actual logins automatically.

## 0.5.0 timing and visual regression

- Start with a second client. Complete all speakers. Wait at least 60 seconds before pressing End standup. Both clients should show the same frozen standup duration while the meeting is ready to end. After End, wait another minute, reload, open history and resolve a topic: the duration and each speaker's recorded seconds must remain fixed. End a separate meeting during a pause; speaker seconds must not include paused time. End early with waiting speakers; elapsed time stops at end. Reopen a finished round by adding a guest before final end; the total clock resumes.
- History must not list the active meeting. Exclude a participant, start and end, then start again: the next meeting defaults to all team members. Test custom questions after switching templates, no-speaker follow-up, and two simultaneous quick-help clicks.
- Verify actual Helix light/dark themes, team picker overlay and click outside, status visibility, normal desktop zoom and the Next action above the fold. Static CSS fixture screenshots are not actual Helix runtime screenshots.

## Focus mode acceptance
- Open existing profile: focus is default. Expand queue, reorder waiting members, collapse. Add a topic, resolve it, open resolved list.
- Switch view to Overview while meeting runs; a second client must stay in its own layout. Verify both see identical speaker and time.
- Save Overview in settings, start next meeting and verify both clients default to Overview.
- Configure timer off; verify no timing UI in live queue, hero or summary.
- Enable overtime chime in settings and start a meeting. Use Meeting options to enable audio explicitly. Verify a single local tone at limit, no tone on pause/offline, and no change to shared records.
- With focus on meeting surface, Alt+Shift+N advances, Alt+Shift+P pauses/resumes. Verify no shortcuts while typing or for viewers.
- Verify mobile, dark theme, history, frozen time and identity using actual matching Helix SDK target.

## 0.7.0 two-column meeting

- In Focus and Overview verify the queue is visible on the left at desktop widths, green rows for completed speakers, blue active row, neutral waiting and subdued absent row. No status text in rows; check accessible labels and tooltip. On narrow windows verify queue follows the active speaker.
- Mark help and follow-up for the same active speaker with the two icon controls. No form should open for a new quick flag. Confirm the matching icons appear in the queue in a second tab. Click again to resolve a quick flag; confirm both clients reflect the change. Simultaneous new flags for the same person/type must not duplicate. Explicit detailed topics remain and can be opened/resolved through queue header or row icons.
- Choose question 2 using the dots in Focus, verify pause/resume does not reset it, verify speaker change resets to question 1, and that local choice does not affect another client. Overview shows all questions.
- Finish the last speaker: details appear below if topics remain, timer freezes; resolve a flag and confirm time remains frozen. Existing history remains readable and resolvable.

## 0.7.1 team chooser

- Open the chooser in the compact header. It should extend beyond the team button, without horizontal scrolling or clipped text.
- Select Create team. Only the create form should be visible; cancel should return to the list and preserve the search. Try a duplicate name; the error should be shown in the form. Create a new unique team and verify default profile and member, then reopen the chooser.
- Repeat with a narrow browser and dark theme. Existing meeting controls, data, and preferences should be unchanged.

## 0.8.1 dual SDK and reliability
- Build and install on each matching Helix version separately, and inspect both Workspace bundle versions.
- Verify `Created By` matches `RxCurrentUserService.get().loginName` for real users (case and domain included). Verify legacy demo data before upgrade. Excluded mismatching events remain stored.
- Pause, resume, finish a round and finish a meeting early; ensure the current unfinished speaker is not counted as completed.
- Test two independent real accounts and direct record access; client actor validation is not server authorization.
- Verify idle polling slows down and a new meeting appears within the idle poll interval under normal conditions.
- Verify release archives and checksums for both install modes. Run `sha256sum -c SHA256SUMS` from the generated release mode directory.

## 0.8.4 acceptance
- Create team with real logged-in user; check display name and login separately. With configured User directory, verify exact login fallback and correct permissions.
- Remove a disposable team after ending all profiles; confirm other client drops selected team on next poll and no history is physically deleted. Check cancellation and active-profile refusal.
- Verify no Sandbox label in settings, normal offline warning remains.
- Run a multi-client standup; test help, pause, next, history and profile save; verify no change to 2-second live event polling.
- No production RLS or atomic deletion/start guard: use test data only.

## 0.8.5 acceptance (supersedes earlier timer, sound, presentation and focus-mode checks)

Verify total time continues through next/previous, no colour warning or audio, no timer settings. Verify active default attendance and inactive member visibility, start and resume, navigation debounce, editable help and history, admin-only view/text write and direct API denial for normal users. Verify native upgrades and host background/CSP for avatar data URIs.

## 0.8.6

See `RELEASE-0.8.6.md` for the targeted User, start, avatar and viewport acceptance checks.

## 0.8.8 acceptance
See `RELEASE-0.8.8.md` for modal, tabs, remote end and compact viewport checks.

## 0.9.0 acceptance
Verify creation modal/cancel/duplicate handling, member row alignment, administrator editing without membership, denied ordinary access, and settings lock during a live meeting. Test with actual Administrator and ordinary user accounts.
