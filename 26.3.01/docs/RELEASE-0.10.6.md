# Helix Standup 0.10.6 — measured reference UI

Based on 0.10.5. Source: user-provided `standup2.zip` (three home screenshots) and nested `html.zip` (`Standup.html` and `index-Cy8G2lH7.css`). The HTML snapshot represents the home view only; no JavaScript or fonts are embedded. Chromium measurements were made offline, without external assets.

| Reference geometry | Value |
|---|---|
| Workspace | 1024 px max including 24 px side padding; 976 px content before scroll gutter |
| Heading | 30/36 px, 700 |
| Subtitle | 16/24 px |
| Header | 118 px min, 24 px padding |
| Tabs | Equal width, 48 px height, gap 8 px, icon 20 px, 2 px active border |
| Team card | 24 px padding, 16 px gap; 130 px with one-line description and count |
| Team name | 18/28 px, 600 |
| Team details | 14/20 px |
| Team icon | 64 px circle, 32 px drawing |
| Buttons | 40 px nominal height, 14/20 px, 500 |
| Button icons | 16 px, stroke 2 px |
| Cards | 8 px radius, 1 px border, reference shadow |

Intentional differences: keep Open Sans (original declares Inter), existing common white home panel, avatar menu, right-side plus, membership request and statistics controls, ongoing status, and borderless action icons. Use 16 px top workspace padding instead of original 32 px to retain compact placement. Existing theme property names retained; default colors are closer to the supplied CSS. Custom Soft overrides icon hover. No network font dependency introduced. Search uses full width and an inset focus ring. Responsive layout wraps the title and controls at small widths. Other views inherit the reference typography and surface/padding scale; history card layout uses the prior history screenshot, not HTML from the nested archive.

No data model changes or new associations. The UI is now packaged in the single application bundle; see SMART-APPLICATION.md. Previous JIT guard retained. Actual SDK compilation, live render, picker behavior and RLS still require Helix verification.
