# Helix Standup 0.10.2

- Native optional Team Description, field ID 536871057, Character max 500, added to existing Team record. No GUID or existing ID changes. Both library and app must be upgraded. Member count includes active, inactive and guest team members. No extra reads for cards.
- Standard, Kort standup, Support and Sprintfokus are available as built-in fallback choices if corresponding records are missing. Admin view can restore missing native Template and Template Question rows explicitly; existing/disabled rows are not overwritten. Use a single administrator for restoration.
- Configuration equality checks retain version and native revision plus header identity, use semantic comparisons for Team/Profile; no suppression of actual conflicts. Client-side optimistic checks are not server atomic.
- Swedish UI errors with unknown technical details logged to browser console; English mode retained.
- Cards: round group icon, title, description, count; existing stats and gear retained (no new favorite behavior). Create team in navbar after theme, tabs Mina team/Sök team. Focus outlines inset to avoid clipping.
- Existing 0.10.1 event authority, reporting projection and RLS limitations remain. Actual Helix SDK build and runtime verification required.

- Soft segmented tabs, uniform gaps and responsive wrapping. At narrow widths the action group wraps below the card text rather than clipping. Existing meeting behavior and access rules are unchanged.
