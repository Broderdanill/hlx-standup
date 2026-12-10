# Helix Standup 0.10.4

UI-finjustering av startsidans top-bar: användaravatar som tydlig menyöppnare, underrubrik under Helix Standup och justerat vertikalt luftutrymme mellan top-bar och första panel. Layouten har förts närmare referensskärmdumparna utan att ändra funktionaliteten.


Visual-only release based on 0.10.2. No native definition, GUID, record field, seed or meeting-engine changes.

## Header and actions

72 px minimum height (responsive), 42 px primary actions, 40 px borderless icon hit areas with 20 px symbols. Profile, About and light/dark switch are inside a disclosure menu; profile and About remain available from the overview, theme on all pages. Escape, outside click, focus leaving the menu and navigation dismiss it. Create team remains the visible primary action. Tabs remain separate under the header.

## Theme in View Designer

Two inspector sections (Theme — Light and Theme — Dark). Values are literal hex colours `#RRGGBB`; blank or invalid values fall back to built-in defaults. Configure primary button, text and hover, page and card backgrounds, foreground and muted text, borders, secondary surface/icon hover and focus. Set primary text contrast deliberately (aim for WCAG AA). Semantic active-meeting green and disabled/error/warning colors remain unchanged. Theme overrides are per component instance; configure the Dashboard and Administration separately. Preserve local view configuration when replacing exported view definitions on upgrade. No runtime external resources.

## Verification

Offline structural, TypeScript/mocked runtime and Chromium fixture tests are not an actual BMC SDK compilation or live Helix test. Existing RLS limitation remains.
