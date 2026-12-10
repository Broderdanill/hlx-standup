# Helix Standup 0.10.5 — JIT template hotfix

Based on 0.10.4. The raw `&&actor;` in the avatar `*ngIf` can be tokenized as the unknown HTML entity `&actor;` by Angular. Move the condition to a boolean getter and use `showProfileMenuAvatar; else moreDots`. No data model change. Layout changes are described below.

Preflight rejects raw entity-like sequences in Angular bindings. Build checks the actual SDK-installed Angular compiler using `parseTemplate` after library compilation and, when available, before compilation. This is a template syntax check, not a full live Helix JIT test.

The installer uses a verified manifest, preserves .git, releases and generated files, backs up overwritten sources and accepts 0.10.4. Actual SDK compilation and live verification remain required. Existing RLS limitations remain.

## UI and View Designer

Common framed home panel, aligned page edges, measured scrollbar gutter, and a live design-time preview with light/dark switch. Inspector color properties retain their names and values. Native `RxDefinitionPickerComponent` using `RegularRecord` replaces record-name text inputs; field IDs remain text inputs. A directly mapped AR form may not be offered by a regular-record picker: retain existing stored value and verify with the target SDK. Preview reads property observables; it does not fetch or write data.

Associations and moving the library into the coded application require a real export/SDK verification; see `ASSOCIATIONS-AND-SCOPE.md`. No unverified definitions are staged.
