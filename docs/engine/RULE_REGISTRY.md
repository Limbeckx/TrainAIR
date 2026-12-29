# Engine rule registry

## Decision register

| ID | Decision | Status | Implementation consequence |
|---|---|---|---|
| ENG-D01 | Python for the first engine prototype | confirmed | Core is independent of UI and device integrations. |
| ENG-D02 | First slice is an 8-week `raise_ftp` plan | confirmed-with-open-detail | Only this slice is accepted by the prototype engine; general 8/12-week goal contract is unchanged. |
| ENG-D03 | Coggan seven-zone power model | confirmed | Zone model name/version are stored with rules and output; zones 1–7 include active recovery, endurance, tempo, lactate threshold, VO2 max, anaerobic capacity and neuromuscular power. Canonical records stay seven-zone; a five-zone view is a deferred presentation projection (`ZONE_PRESENTATION.md`). |
| ENG-D04 | Five session families | confirmed-with-open-detail | Recovery, endurance, threshold development (including sweet-spot/threshold variants), VO2 max and long endurance are represented; doses remain open. |
| ENG-D05 | FTP assessments at start and week 8 | confirmed-with-open-detail + external-validation | Placeholder representations only; protocol, screening, safety wording and FTP history need qualified review. |
| ENG-D06 | Deterministic engine; no AI in V1 | confirmed | Identical canonical input and rule content produce identical canonical output. |
| ENG-D07 | Rules live in a small set of separate files | confirmed | Rule groups are separate from UI/onboarding; editing UI and permissions are deferred. |
| ENG-D08 | Rule sets are validated and versioned | working-assumption | Invalid/unresolved sets are rejected before generation; output records version and content hash. |
| ENG-D09 | Storage port and in-memory synthetic adapter | working-assumption | No database selection or real storage dependency. |
| ENG-D10 | Synthetic riders for development | working-assumption | No real-rider deployment or clinical claim. |
| ENG-D11 | Numeric progression/recovery/interval-dose rules | open | Unresolved values are omitted and block production generation. |
| ENG-D12 | Structured training experience profile selection | confirmed-with-open-detail | Required picklist `New to structured training` / `Some structured rides` / `Experienced with structured training` selects tagged session templates via `sessions_for_experience`. In the test-only complete fixture week 1 has 3 / 4 / 5 sessions respectively (endurance+long endurance; +sweet_spot+VO2 max; +threshold), all 45 minutes. Actual availability, caps, blocked dates, long-ride day, equipment and rider confirmations remain authoritative. See `STRUCTURED_EXPERIENCE.md`. |

## Rule groups

| Group | Status | Source | Values |
|---|---|---|---|
| `prototype` | open | ENG-D02 / ENG-D11 / ENG-D12 | Goal type, 8-week slice, zone model, families, unresolved numeric register, assessment placeholders and optional `experience_levels` session-template tags |

## Unresolved required numeric rules

| Rule | Status | Source | External validation | Open point |
|---|---|---|---|---|
| `weekly_progression_percent` | open | ENG-D11 | true | No reviewed weekly progression value is available. |
| `recovery_week` | open | ENG-D11 | true | No reviewed recovery-week frequency or volume-reduction rule is available. |
| `interval_dose` | open | ENG-D11 | true | No reviewed interval repetitions or work-rest ratio is available. |
| `session_duration_minutes` | open | ENG-D11 | true | No reviewed session-duration rule is available. |
| `long_ride_progression` | open | ENG-D11 | true | No reviewed long-ride progression rule is available. |

No production value is supplied for these rules. A rule with unresolved metadata fails closed with `UNRESOLVED_REQUIRED_RULE` and returns zero sessions.

## Zone and intent policy

The synthetic fixtures contain explicit display ranges solely to exercise mechanics. They use the canonical seven-zone Coggan labels and reject gaps and overlaps; the core does not interpolate. Zone 5 is `VO2 max`, Zone 6 is `anaerobic capacity`, and Zone 7 is `neuromuscular power`. Sweet-spot range work crosses the Zone 3/4 boundary; sweet-spot and threshold remain session intents under threshold development and are not inferred from a zone number alone. A proposed five-zone presentation mapping is documented in `ZONE_PRESENTATION.md` and is not implemented as a UI here.

Production boundary policy remains `confirmed-with-open-detail` until reviewed. No universal weekly progression percentage, rigid intensity distribution, recovery-week frequency, interval dose, session duration or long-ride progression is approved here.

## Assessment placeholders

Start and week-8 assessments are represented only when explicitly present in a fixture. They carry `confirmed-with-open-detail+external-validation`, a warning and `external_validation: true`. They never auto-populate a new FTP value. FTP and critical power remain separate concepts.

## Open rule-set decisions

- Rule schema, semantic-version format, canonicalization and hash algorithm are working assumptions.
- Rule-set ownership, sharing, roles, editing permissions, safety-critical fields, activation approval, rollback, audit and effect on existing plans are open.
- Feasibility thresholds and distinct planning behavior for the other goals are open.
- No activation of the production draft is implemented or permitted by this PR.

## Current deployment-scope note

ENG-D02 remains the accepted prototype engine slice, not automatic approval for the first real pilot. The general four-goal and 8/12-week contracts remain unchanged until Eyup explicitly narrows the pilot. Production numeric rules remain blocked. Rule-set sharing and multi-rider ownership decisions move to Later; owner-boundary preservation and activation/rollback/audit approval remain current LAN requirements.
