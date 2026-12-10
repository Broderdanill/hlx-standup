# Helix Standup 0.8.9

- Create team opens a modal on the home view; after successful creation, existing team settings open. Cancel/Escape/backdrop do not create a team.
- Member row controls align with the name input; login is on the second row, active checkbox has accessible label.
- AR Administrator (group ID 1) can manage other teams through Discover > Settings, without being made a member or starting meetings as a nonmember. Check native current-user group information, with exact current-login lookup of User fields 101/104 as fallback. Failure does not grant administrator access. The User lookup and group shape need verification on both real SDKs. Active-meeting settings lock remains.
- No new definitions or RLS; native record permissions still determine server access. This is a UI access rule, not server authorization.

The User lookup is independent of the configurable directory mapping. A group lookup error does not grant Administrator access. Nonmember administrators edit via the Discover tab. Group membership must be verifiable from the native current-user session or User form; SDK shape and permission behavior are not validated against live Helix. Group refresh is cached for 30 seconds; administrator writes recheck access. Team and initial profile creation are separate server writes and are not transactional.
