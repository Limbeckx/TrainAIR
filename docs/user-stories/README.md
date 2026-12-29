# Cycling training app user stories

This directory contains the supplied V1 user-story source and 45 individual story files.

## Source files

- `../requirements/Cycling_Training_App_Requirements_v2.docx`: the supplied
  requirements document. The historical index statement below identifies it as version 2.0
  working draft dated 26 December 2026, but that statement is **not independently verified**
  against the binary. `../engine/TRACEABILITY.md` records a reported 2.5-header/2.4-control-table
  discrepancy; that discrepancy also remains unverified. No corrected version is asserted here.
- `Cycling_Training_App_User_Stories_v1.md`: unchanged copy of the supplied
  `Cycling_Training_App_User_Stories_v1-2.md` attachment. It contains all 45 stories,
  their YAML metadata, scope, draft acceptance criteria, and open points.
- `US-001.md` through `US-045.md`: individual Markdown files initially generated from that source and now maintained as the current working story records.
- `../requirements/Single_Rider_LAN_Supplement.md`: current single-owner home-LAN scope, design constraints, release gates, and open product decisions.

Earlier repository documentation reports that the requirements DOCX is available and that its Section 2
decisions, Section 3 non-functional requirements, Sections 4–12 detailed guidance, and Section 13
open/validation register were used to verify the stories’ requirement references. Those checks are
historical reported evidence, not independently repeated binary verification in this pass. The source
remains a working draft: proposed, open, and externally validated items are not confirmed requirements.

## Status and review conventions

- `confirmed`: scope explicitly decided by Eyup.
- `confirmed-with-open-detail`: scope decided, but implementation rules remain open.
- `working-assumption`: used for drafting but not confirmed.
- `proposed`: retained for drafting, not approved.
- `open`: not implementation-ready.
- `validation: required`: official terms, specifications, or qualified professional
  review is required.

Status applies to story scope, not every acceptance criterion. Draft acceptance criteria
are not approval of a technical design. Stories marked `open`, `proposed`,
`working-assumption`, or `validation: required` must not be treated as implementation-ready
without resolving their open points.

Confirmed V1 non-goals remain: no AI features, mobile clients later, head units other
than Karoo later, the goal “get faster” dropped, and engine-editing presentation and
permissions deferred.

## Current single-rider LAN scope

The current milestone is one authenticated owner using web/LAN from an LXC or VM, with account recovery and protected sessions. Real data requires Gate A, actionable real-rider plans require Gate B, and multi-rider or internet expansion requires Gate C. Multi-rider tenancy and internet exposure are Later.

The individual story files and the supplement govern this current-milestone overlay. The combined story file remains an unchanged historical source. Original web-and-desktop criteria remain explicitly deferred/open in US-001 and US-041. Open decisions, including four goals versus an 8-week `raise_ftp`-only pilot, 8/12-week options, desktop priority/packaging/timing, registration policy, and Strava triggers, are not silently resolved.

## Repository use

The individual files retain stable story IDs and are intended for requirements review,
issue linkage, and later implementation planning. They do not implement application
behavior.
