# Backlog and verification

Last updated: 2026-12-12. Status reconstructed from the repository and latest reported issues. This is not a complete list of historical requests.

## P0 — Verify latest fix (implemented, production regression pending)
- [ ] On the published dashboard, reload data and verify known expired/generic Jooble URLs are absent from Matched Jobs.
- [ ] Verify remaining Jooble-only unresolved/reachable listings appear in Human Verification with availability evidence, and known closed ones are rejected (where present in the snapshot).
- [ ] Verify both reported Galician and logistics examples are rejected if present; verify optional Galician and technical logistics software support are not rejected by those rules.
- [ ] Verify closed vacancy description actions are hidden and previous review evidence is retained.
- [ ] Verify current search timestamp, existing browser decisions, filters and application tracker are unaffected.
- [ ] Inspect the next scheduled or explicitly authorized manual search: verify request budget, quality-gate behavior, source counts and new search timestamp. Do not dispatch a paid search solely to update docs.

Implemented: f66124c and 79b6d78. Latest push deployment reported success. Tests for the concrete examples and offline gate are in test_collect.py; production smoke testing has not been independently completed.

## P1 — Improve availability quality (proposals, not approved implementation)
- [ ] Measure how many Jooble-only results are closed, reachable or unverified. Consider a provider-specific expiry strategy based on evidence, not just HTTP 200.
- [ ] Evaluate false positives/negatives in alternate links and non-Jooble sources; no equivalent general availability checker is currently confirmed.
- [ ] Evaluate whether permitted page content signals or structured vacancy expiry dates can improve verification without bypassing restrictions or expanding quota. Respect source access policies.
- [ ] Review language and industry regex coverage using real false positives/negatives. Add regression tests before changes.
- [ ] Check the actual results of experimental Spanish query variants; keep the six-request budget.
- [ ] Verify description redistribution permissions for public sources before expanding description publishing.

## P2 — Recover historical context
- [ ] Review the requested ChatGPT export privately when it becomes available; extract only project-relevant, non-sensitive decisions and unfinished tasks.
- [ ] Reconcile archive history with current code; label historical, superseded and proposed decisions separately.
- [ ] Update AGENTS.md, PROJECT_CONTEXT.md, DECISIONS.md and this backlog. Never commit the raw archive or personal information.

## Definition of done for changes
Relevant automated tests, clear verification results, no unintended API calls, and updated documentation for material changes. Record untested behavior honestly.

## Hardware/infrastructure regression (2026-12-12)
- [ ] Verify La Casa del PC — Tecnico de soporte moves from Matched Jobs to Rejected with Hardware / infrastructure mismatch after a code deployment, without a new search.
- [ ] Verify incidental hardware knowledge, ASIR alone, application/product support and software-oriented logistics support remain eligible for ordinary screening.
- [ ] Review other infrastructure-heavy generic HelpDesk listings for false negatives and false positives; tune using real examples, not blanket keyword rejection.

## Vacancy card UI verification
- [ ] Verify best-fit company preview, expansion/collapse, hidden new counts, filters, decision persistence and mobile layout after deployment. Automated regression assertions added; local execution not confirmed.

## Unified card layout verification
- [ ] Verify company frame and named footer, expanded rows, independent location and vertical status order across all vacancy views and mobile widths; CI pending.

## Aggregator and Trabajo.org regressions
- [ ] Verify reported Trabajo.org URL is absent from Matched Jobs and listed as unavailable where present; other unverified Trabajo.org-only URLs appear in Human Verification.
- [ ] Verify unrelated JobLeads labels render separately as employer not specified; named employers still group. Check real employer metadata before adding extraction rules.

## Hospitality operations regression
- [ ] Verify the reported hotel operations/maintenance listing moves to Rejected in the existing snapshot and hotel software support remains eligible. Review any false positives from operational titles with hospitality context.

- [ ] Verify 2b70cd1 in Chromium and the Supabase dismissal log after migration.

## Supabase setup and verification
- [ ] Run setup SQL, create two users, disable public signup, allowlist their UIDs; verify unauthorized users and anon cannot read or write.
- [ ] Verify login, sign-out, local import, note persistence, two-device sync, simultaneous edits/deletes, offline recovery, session expiry and mobile layout. Automated local tests added; real database not yet configured or tested.
- [ ] Review multi-tab pending-cache behavior and password recovery UX before broader rollout.

## Authored notes and overrides verification
- [ ] Verify two accounts add notes concurrently to the same job, edit/delete own notes, legacy migration and status clearing retain notes; verify work-format override sync/filter/reset and original evidence. CI and live verification pending.

## Queue and dismissal feedback verification
- [ ] Run `supabase/dismissals.sql`; verify RLS and trigger insertion, no duplicate events, reason/comment and undo/restore history.
- [ ] Verify active queue, application tabs, company promotion and progress, bulk dismissal, exclusion/reset and multi-device sync. UI tests added; CI pending.

- [ ] Verify status-transition fix with two saved notes, Dismiss/restore/Consider and subsequent application workflow. CI pending.

- [ ] Verify Applied default, all four statistic shortcuts and confirmed legacy cleanup across devices; CI pending.

- [ ] Verify Tavernes/Xeraco administrative role is removed from Matched Jobs after build; confirm generic and technical support regressions and Jobbydoo grouping. CI pending.

- [ ] After deployment of 9f850ff, verify mixed administrative and promotional roles in review and the 39H support operator in matches if still present.

## Joint language and developer screening (497713f)
- [ ] Verify on Pages that Jobgether bilingual IT and experienced Power Automate developer positions leave matches while AI Agent Tester stays eligible if present.

## Authentication and scheduling (7b5730d)
- [ ] Verify persistent sessions with real accounts after browser restart.
- [ ] Check the next scheduled run. No schedule event recorded by 12:13 Madrid on 2026-12-13.

- [ ] Verify first 09:17 and 10:17 scheduled events under bbd0f39 and check that only one collects when the first saves results.

- [ ] Inspect indexed verification counts after the next live collection with 99077ff. Retire link_audit.json when the audited snapshot is replaced.

- [ ] Verify manual review handoff on two real signed-in devices after 8dd55ea.

- [ ] Verify first live rollover after 1899630 and retire the one-time recovery fixture after the next saved snapshot.

- [ ] Verify tab-specific company dismissal across signed-in devices after 2022776.

- [x] Select individual vacancies across companies for one dismissal with shared feedback (a64802a). Browser regression coverage includes cancellation, tab isolation and persistence. Verify the deployment workflow for the browser result.

- [x] Add page selection and bulk approval with confirmation in Human Verification (6298e72). Regression coverage includes collapsed companies, partial selection, pagination, reload and a mocked two-member workspace.
- [ ] Verify a batch approval with two signed-in devices on the live workspace.
