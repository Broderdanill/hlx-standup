# Helix Standup 0.10.7

Smart application, no separate library. Upgrade from 0.10.6.

- Unframed secondary navigation, unchanged home header.
- Team information, members, questions and meeting options separated.
- Native optional Team Avatar field 536871015 (Character, 16384 chars); 96×96 JPEG Data URI, same compression as user avatars. Save via existing settings transaction; existing teams without image retain group icon. Visible in both catalog tabs.
- No record GUID or view ID changes. No change to RLS or association status. Existing revision-based storage remains.
- Real SDK compilation and import must be verified; back up data before upgrade.
