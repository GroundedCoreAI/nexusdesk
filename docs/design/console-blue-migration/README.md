# Console blue-style migration

> Status: **contract (v2.2), implementation pending**, 2026-11-28
> Source: `docs/design/ui-spec.md` **v2.2**, section 5.4 / 5.5 and appendix A.
> Goal / route authority: `docs/requirement/console-blue-style-migration/README.md`

This folder is the page-level contract for the management console. Each page
keeps its information architecture and behavior, but adopts the **single blue
workbench visual system** (`--sk-*`) used by the login page, enterprise workspace,
platform overview, and Skill library. Those four pages are the visual reference,
not an exception to the migration.

## Visual system (normative)

- The whole console has **one** visual system: the `--sk-*` tokens defined in
  `styles/tokens.css`. All pages consume the same primary, surface, and status
  tokens; no page keeps a second set of color values.
- Page CSS consumes `--sk-*` directly. Cleanup means deleting superseded color
  values from source CSS, not layering higher-priority overrides on top of them.
- The transitional stylesheet `styles/legacy-blue-console.css` and its
  `main.tsx` entry are deleted after the global token migration and per-page
  cleanup (task T-8); they are not part of the target architecture.

## Shared rules

- Desktop CSS viewport is the sizing input; device pixel ratio is ignored.
- The sidebar remains visible on desktop: 184px expanded or 72px icon rail.
- Reference viewports: `1280x344`, `1280x720`, `1366x768`, `1440x900`,
  `1536x864`, `1600x900`, and `1920x1080`.
- A page is not complete until its default, hover, focus, selected, disabled,
  loading, empty, and error states are checked in real Chrome at every
  reference viewport. Unexecuted checks are never recorded as passed.
- No page-level horizontal overflow; horizontal scrolling only inside local
  scroll wrappers. Content areas may scroll vertically.

## Page contracts

`access-control.md`, `agents.md`, `approval.md`, `channels.md`,
`conversations.md`, `evaluation.md`, `handoff.md`, `knowledge.md`,
`memory.md`, `models.md`, `observability.md`, `service-apps.md`, `tools.md`.

Each table is the required 6.2 component-difference record. Browser
measurements and final evidence are added after each page is checked in real
Chrome. The page list is subject to open item 4 (quality dashboard, runtime
monitoring, audit, extensions) in the goal README.
