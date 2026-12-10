# Helix Standup 0.8.8

Based on 0.8.7, same bundle IDs and native definitions. Both SDKs are independent builds.

- Home: separate Mine/Discover tabs with independent search queries, keyboard left/right/Home/End support, default Mine on return from meeting, grouped team cards retained. Plus is on the right of Create team.
- Profile and About: modal overlays, home remains rendered and inert while dialog is open, close via button/backdrop/Escape; focus restoration and tab trapping; profile controls are disabled during avatar work. Opening and closing does not reload or reset the home tab or search. Saving profile stays in the popup for further editing. Uncommitted image changes are discarded on next opening.
- End: all clients watching a meeting return to home after server-confirmed end via polling, reload or concurrent action reconciliation. Historical meetings explicitly opened remain in history. Existing leader end action still goes home.
- Layout: reduce navbar height/margins, fill measured blank top gap up to 96 CSS px for fullPage mode, do not cover a visible shell header. Sticky navbar with opaque top edge. Actual Helix container must be verified.
- No new native definitions/fields/GUIDs or event types. Open Sans preference and all 0.8.7 functionality retained. Server RLS is not implemented. Sandbox only. No actual BMC SDK or server is present in offline tests.

## Acceptance on both target SDKs
1. Open Mine, then Discover. Search in both; switch back and confirm independent searches. Check empty states and membership requests.
2. Open About and Profile on Discover; close with X/Escape or backdrop, verify active tab and search remain. Upload/save/delete own avatar. Confirm background interaction is blocked while modal is open. Check dark mode.
3. Two clients join one meeting. End from leader and verify both return to Mine within successful polling cycle. Check manual history selection still works. Test during a simultaneous help update and reload.
4. Check navbar near top of full-page workspace, not over Helix header, and sticky navigation during long settings scroll. Test 320px and desktop in both themes.
5. Build/deploy both packages, verify user directory mapping and record permissions on server. Re-load all clients. Use upgrade with seed-free packages. Clear old generated .sdk-build trees if low on disk; do not remove release or source.
