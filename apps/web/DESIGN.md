# TrainAIR frontend design guidelines

Source: Flowstep file **TrainAIr (v1)**, Forest Cadence theme, adapted into the
`apps/web` prototype.

## Principles

- Calm, readable, sporty, and approachable.
- Clear hierarchy and generous spacing.
- Support responsive web and desktop layouts.
- Use synthetic data only in prototypes.
- Do not imply AI coaching or medical clearance.

## Design tokens

The prototype uses semantic CSS custom properties for background, foreground, card,
primary action, muted content, accent, border, and focus ring. Light and dark values
are defined in `apps/web/src/styles.css`.

Typography: DM Sans with system fallbacks. Display headings use a tight letter-spacing.
Spacing and radius follow a compact, consistent rhythm. Shadows are intentionally
limited.

## Components and interaction

- Goal options use native radio inputs inside labels.
- Non-event goals show an 8/12-week radio group.
- Event goals hide duration and omit `duration_weeks` from submission.
- Selected states use border and background in addition to the checked control.
- Controls have explicit accessible names and visible focus outlines.
- Status is conveyed with text as well as color.

## Contract alignment

Goal values must remain `event`, `raise_ftp`, `get_fit`, and `ride_farther`.
Non-event submissions include `duration_weeks` as the number `8` or `12`.
Event submissions contain only `goal_type: "event"`.

## Accessibility review still required

The prototype includes semantic labels and focus styles, but it has not undergone a
full WCAG audit. Before release, test keyboard order, zoom/reflow, contrast in both
themes, screen readers, and reduced-motion preferences.
