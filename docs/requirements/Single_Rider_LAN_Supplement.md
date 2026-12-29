# Single-rider home-LAN requirements supplement

## Document control

| Field | Value |
|---|---|
| Status | Proposed for Eyup's review; no release-gate approval is claimed |
| Supplement version | 0.1.0-draft |
| Date | 2026-12-29 |
| Repository baseline | TrainAIR `main` at `699152d030f941e49bd99b36a86549905a7629d82fee4cbc0603684aa499ca7b` |
| Related requirements | `Cycling_Training_App_Requirements_v2.docx`, unchanged by this supplement |
| Current story records | `docs/user-stories/US-001.md` through `US-045.md` |
| Historical source | `docs/user-stories/Cycling_Training_App_User_Stories_v1.md`, unchanged |
| Issue-mutation plan | `../engine/SINGLE_RIDER_LAN_ISSUE_PLAN.md` |

This supplement defines the current deployment milestone without rewriting the historical requirements or combined user-story source. Where an individual story conflicts with the confirmed single-rider scope, the individual story's current-scope note and this supplement govern only the current-milestone overlay. Original web-and-desktop, multi-rider, and other deferred criteria remain visible in the individual story records for later review; they are not silently withdrawn.

The existing traceability document reports a requirements DOCX header version 2.5 and document-control version 2.4 discrepancy. The binary was not independently extracted during this documentation pass, so local verification and any DOCX correction remain open. No version discrepancy is silently resolved here.

## 1. Confirmed current scope

- One authenticated owner uses TrainAIR over Eyup's home LAN.
- The deployment target is an LXC or VM, not a loopback-only developer process.
- The owner needs registration or bootstrap, sign-in, sign-out, account recovery, and protected sessions.
- Synthetic or test-only data remains the only permitted data until Gate A is explicitly accepted.
- No actionable real-rider plan is permitted before Gate B.
- Multi-rider accounts, cross-rider tenancy, and internet exposure are Later products and require Gate C.
- Existing fail-closed validation, optimistic revisions, secret handling, synthetic/test-only markers, and actionability gates must be preserved.

## 2. LAN design constraints

The following are design constraints for the architecture PR, not claims that the controls already exist:

1. **Owner access:** no anonymous access to owner data. Define owner bootstrap, registration policy, sign-in/sign-out, recovery, session expiry, revocation, and authorization tests.
2. **Network boundary:** use an HTTPS reverse proxy with same-origin frontend and API traffic. Do not expose ports `4173` or `8787` directly. Do not disable or bypass Host or Origin validation.
3. **Local development:** retain the existing loopback-only defaults. LAN deployment is a separately reviewed configuration, not a local-development workaround.
4. **Browser protections:** specify secure cookies, CSRF protection, session handling, and validated Host/Origin rules before real data.
5. **KarooMCP:** coordinate TrainAIR and KarooMCP HTTPS callback configuration. `HAMMERHEAD_PUBLIC_BASE_URL` and the Hammerhead-registered callback must match exactly. Plain HTTP can expose MCP bearer keys and OAuth codes.
6. **Identity boundary:** TrainAIR owner authentication is distinct from Hammerhead OAuth. One must not be treated as proof of the other.
7. **Production onboarding:** provide reviewed manual onboarding and remove synthetic identities and fixture values from deployed runtime. Synthetic fixtures may remain in tests.
8. **Data operations:** specify encryption, tested backup and restore, retention, deletion, audit logging, monitoring, incident response, rollback, and support ownership.
9. **Module boundary:** authentication, reverse-proxy, storage, and deployment adapters remain outside the pure deterministic engine. The engine stays network- and authentication-independent.

Closing public registration after owner bootstrap is a proposed policy, not a confirmed decision.

## 3. Open product decisions

| Decision | Current treatment |
|---|---|
| First pilot scope | The existing four-goal and 8/12-week contracts remain unchanged. Whether the first real pilot is only the 8-week `raise_ftp` slice requires Eyup's explicit decision. |
| Desktop client | Web/LAN is the current-milestone overlay, not a replacement for the original web-and-desktop criteria. US-001 and US-041 retain those criteria explicitly as deferred/open. Desktop priority, packaging, operating systems, and timing remain open; no sequencing is chosen. |
| Registration policy | Owner bootstrap is required. Whether public registration closes afterward is proposed and undecided. |
| Strava | Manual sync first is the recommendation. Automatic 14-day sync on every app open remains unimplemented pending terms, privacy, retention, rate-limit, and trigger review. |
| Real-data and actionable-plan approval | Named reviewers, evidence, retention periods, and acceptance records remain open. |
| PR #70 and issue #37 process | PR #70 is merged. PR #69's body says it did not close #37. GitHub records a separate manual `closed` event by Limbeckx at 2026-12-29T11:14:26Z, one second after PR #69 merged, with no commit ID; the causal attribution is unverified. Ratification or reopening requires Eyup's decision. |
| Requirements DOCX | Local binary verification and document-control correction remain open. |

## 4. Release gates

- **Gate A, real data:** approve the pilot charter, named owners and reviewers, safety and privacy controls, owner access, encrypted persistent storage, tested backup/restore and deletion, production onboarding, LAN deployment controls, audit logging, monitoring, incident response, and the support runbook. Until then, use synthetic data only.
- **Gate B, actionable plans:** separately approve production numeric rules, qualified safety and cycling review, resolved-slot behavior, rider confirmations, actionability activation, audit, and rollback. Merged prototype code is not actionable-plan approval.
- **Gate C, expansion:** separately approve multi-rider isolation, cross-rider authorization, internet exposure, public threat modeling, and any hosted processor or transfer requirements.

`REAL_USER_PILOT_READINESS.md` must add a single-owner authenticated LAN option between its local-only Option A and multi-rider Option B, and apply B17 to that LAN option. Until that document is updated and approved, this supplement does not claim that its gate checklist has been satisfied.

## 5. Story and issue traceability

| Current requirement | Stories and issues |
|---|---|
| One owner, account recovery, no anonymous access | US-001, US-002, US-041; #1, #2, #41 |
| Production manual onboarding without synthetic runtime identities | US-004; #4 |
| Qualified review before any actionable real-rider plan | US-011 and US-031 through US-035; #11 and #31 through #35 |
| Security and privacy as LAN release blockers | US-042 and US-043; #42 and #43 |
| Current Karoo staging and retry evidence | US-019 through US-022; #19 through #22 |
| Strava decisions before implementation | US-023 and US-024; #23 and #24 |
| FIT import after LAN security work | US-027 and US-028; #27 and #28 |
| Saved-plan retention and acceptance | US-036; #36 |
| Rule validation, activation, rollback, and audit | US-039; #39 |
| Authentication/deployment stub registration and module map | US-044 and US-045; #44 and #45 |
| Multi-rider and internet expansion | New Later issues N9/N10 in `SINGLE_RIDER_LAN_ISSUE_PLAN.md`; Gate C |

## 6. Verification boundary

This supplement is documentation only. It does not implement authentication, change network configuration, approve real data, activate actionable plans, execute live OAuth, mutate a Hammerhead workout, close or reopen an issue, or merge a pull request. Those actions require separate evidence and Eyup's explicit approval.
