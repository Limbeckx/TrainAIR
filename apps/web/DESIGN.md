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
primary action, muted content, accent, border, danger, and focus ring. Light and dark values
are defined in `apps/web/src/styles.css`.

Typography: DM Sans with system fallbacks. Display headings use a tight letter-spacing.
Spacing and radius follow a compact, consistent rhythm. Shadows are intentionally
limited.

## Components and interaction

- Onboarding is a five-step local wizard: Profile & eligibility, Choose your goal,
  **Getting the basics in**, Effort & equipment, Review & confirm. The old Availability
  step is removed.
- The header shows a synthetic rider chip; every step uses imported synthetic values as prefilled
  starting points.
- Goal options use native radio inputs inside labels.
- Non-event goals show an 8/12-week radio group.
- Event goals hide duration and show event date, distance, elevation and ambition fields.
- Effort measurement uses native radios; FTP source, method and date are validated only when FTP
  watts are entered, and FTP may be left blank when unknown.
- Getting the basics in (step 3 of 5) uses seven Monday–Sunday rows, each with an availability
  checkbox and hours input, plus a calculated weekly total. Unchecked days are unavailable;
  checked days require positive hours convertible to whole minutes. Structured training experience
  is a native select with the three canonical values. Preferred long-ride day and Plan start date
  are on this step, alongside max sessions per week, indoor/outdoor preference, optional blocked
  date ranges, and rider-only notes. Recent break, Other training and the IANA timezone input are
  not present; planning is day-level only with no clock-time/hourly placement.
- Review groups values into Profile, Goal, Getting the basics in, Effort & equipment and
  Scheduling basics sections.
- Confirmation is an explicit checkbox required before completion, and it resets whenever the rider
  edits data or navigates back a step.
- Completion shows a local contract-shaped JSON preview; no engine plan is generated or saved.
- “Open scheduling calendar” posts the explicit planning request and rider decisions to the local
  `127.0.0.1` JSON API. The calendar shows conflicts, returned alternatives, candidate/selected/
  confirmed/pending/declined states, and explicit controls to choose, confirm, decline, or adjust
  inputs; nothing is ranked or preselected.
- Selected states use border and background in addition to the checked control.
- Controls have explicit accessible names and visible focus outlines.
- Status and validation are conveyed with text as well as color.

## Contract alignment

Goal values must remain `event`, `raise_ftp`, `get_fit`, and `ride_farther`.
Non-event goals include `duration_weeks` as the number `8` or `12`.
Event goals use event fields instead of `duration_weeks`.

Recent riding daily availability maps to `availability_minutes` (`mon`–`sun`) in the onboarding
submission and to `soft_preferences.weekday_targets` in planning-request 0.4.0: checked days send
positive whole-minute values; unchecked days send `0` and receive no scheduling placements.
Preferred long-ride day maps to `hard_constraints.long_ride_day`; Plan start date maps to
`plan_start_date`; max sessions, preference and blocked date ranges remain hard/soft scheduling
inputs. `time_zone` is not part of the UI or planning-request 0.4.0 because scheduling is
day-level only.
Structured training experience is one of `New to structured training`, `Some structured rides`,
or `Experienced with structured training`, and is sent in planning-request 0.4.0 and engine-input
0.2.0-draft. Legacy `weekly_hours`, `recent_break`, and `other_training` fields are not part of
the UI, submissions, fixtures, or active validation.

The confirmed onboarding object follows `onboarding-submission.schema.json`:

- `rider_id` and `submission_id` are synthetic UUIDs.
- `import_sources` contains one synthetic demo import with a fixed UTC timestamp.
- `imported_values` contains the untouched synthetic prefill.
- `rider_corrections` contains changed or added values. If a rider clears an imported value,
  the effective value is omitted and its key is listed in `rider_corrections.removed_fields`.
  This covers cleared FTP watts/provenance, unknown heart rate or weight, and `duration_weeks`
  when the selected goal is `event`.
- `rider_corrections.adult_confirmed` records the explicit 18+ gate; it is submission metadata,
  not a field to map into `engine-input`.
- Effective onboarding values are computed by copying `imported_values`, deleting keys listed in
  `removed_fields`, then applying remaining `rider_corrections`; a field cannot be both removed and
  corrected. `removed_fields` is local to the onboarding submission and must be interpreted before
  mapping to downstream contracts. The adapter rejects removal/correction conflicts, so this is
  equivalent to the earlier wording for valid inputs.
- Event fields are included only for an `event` goal. Event ambition is editable in the prototype;
  the synthetic email is read-only and labelled as such.
- `submission_status` is `confirmed` and `confirmed_at` is present.

The prototype does not generate `engine-input`, a training plan, or any prescription. Safety
screening wording and outcomes remain deferred for qualified review. Step changes move focus to
the step heading and update a polite live region, but a full WCAG audit is still required.

## Accessibility review still required

The prototype includes semantic labels and focus styles, but it has not undergone a
full WCAG audit. Before release, test keyboard order, zoom/reflow, contrast in both
themes, screen readers, and reduced-motion preferences.
