# Helix Standup 0.8.4

- Existing bundle and native definitions unchanged. Upgrade 0.8.3; no reseeding.
- Team removal in settings: confirm, inspect all enabled profiles for active meetings, save Enabled=N with existing version checks. Child profiles and events stay intact; application filters them out. Selected team is checked on poll and before event writes. No atomic server-side transaction; concurrent starts/removal and older clients remain a risk. No permanent purge. Server record permissions still apply; RLS is not implemented.
- Creator display name: try native current-user object (fullName, displayName, first/last name, name); if unavailable, exact configured User directory lookup; last resort login. Linked member display names can be edited. Actual SDK current-user shape needs verification; configure directory if required.
- Remove hardcoded Sandbox label; keep offline warning.
- Cache most recent event stream projection if all fetched authoritative event row fields are unchanged; no incremental server query or reduced polling frequency. Invalidate across identity and compare raw payload, created timestamp, actor and order. Map-based replay avoids linear meeting searches. Skip unchanged profile writes. Stable directory row tracking.
- Existing access rules and live polling remain. Team enabled check adds one native read before event writes and during selected-team polling. This is a correctness tradeoff, not a network throughput improvement. No production performance measurements.
- Reload all clients after upgrade; do not mix old clients. Verify real SDK compilation and two-user acceptance. Do not use confidential meeting data before RLS is implemented.
