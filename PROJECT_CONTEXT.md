# Project context

Last reconstructed: 2026-12-12. Baseline code: [79b6d78](https://github.com/catcherz/job-radar/commit/79b6d784635a27a7a92c43339542b244cf450c30).
This is a provisional handover based on repository documentation, source/diffs, workflow configuration and the latest reported issues. The full earlier chat archive has not yet been reviewed. Do not treat this as a complete history.

## Product
Job Radar is an English-language, static job-search and screening dashboard for opportunities in Asturias, Spain and Europe. Customer-facing support is the priority, followed by technical/IT support, suitable junior/manual QA and junior developer (Java/API) roles. Spain-compatible remote work is important; hybrid/on-site and relocation opportunities are also represented. Ordinary employment and explicitly indicated freelance/contractor work are eligible. No candidate identity or CV is published.

- Repository: https://github.com/catcherz/job-radar
- Dashboard: https://catcherz.github.io/job-radar/
- Search workflow: https://github.com/catcherz/job-radar/actions/workflows/daily.yml

## Architecture
| File | Responsibility |
| --- | --- |
| `collect.py` | Python collection, classification, scores, deduplication and availability screening |
| `state.json` | Search history/state used by collector |
| `site/jobs.js` | Generated vacancy snapshot |
| `site/index.html` | Dashboard and browser-local application decisions |
| `build_site.py` | Build cache-safe static Pages output in `_site`; apply offline snapshot quality gate |
| `test_collect.py` | Python matching/collection regression tests |
| `test_ui.py` | Playwright browser interaction and responsive-layout tests |
| `diagnose_google_jobs.py` | Google Jobs diagnostic script |
| `.github/workflows/daily.yml` | Scheduled/manual search and push-triggered deployment |
| `.github/workflows/test-google-jobs.yml` | Google Jobs diagnostic workflow |

## Collection and deployment
- Automated feeds: Remotive, Arbeitnow, plus optional SerpApi Google Jobs discovery of indexed public listings, including LinkedIn, Indeed and InfoJobs. No direct LinkedIn/Indeed/InfoJobs API integration. Manual portal shortcuts remain available.
- Google Jobs budget: six requests per search, normally 186 or fewer per 31-day month before manual/diagnostic runs. Confirm actual provider quota separately.
- Query allocation per README: three customer-service searches, one Asturias technical-support search, one rotating technical-support query, one alternating junior QA/Java query. Spanish contractor variants rotate within the same budget.
- Scheduled search: 09:17 Europe/Madrid with a conditional 10:17 backup (bbd0f39). Manual search requires authenticated GitHub Actions workflow dispatch. Search runs update state and snapshot; code pushes to configured paths test and deploy existing snapshot without collection. Markdown-only changes are not among the configured push paths.
- Workflow uses Python 3.12; local collection supports Python 3.10+ per README. Push workflow installs Playwright 1.51.0 and Chromium for UI tests.
- Refresh data reloads the published snapshot, not a live search. Last search shows the collection timestamp, not deployment time.

## Screening and UI
- Matched Jobs: suggested matches start at 60/100; strong matches at 80+. Scores are heuristic.
- Human Verification: uncertainties about eligibility, languages, tools, QA experience or availability. Rejected: definite mismatches and known unavailable links, with reason/evidence.
- Relevant entry-level or transferable QA experience can match; unclear QA experience or up to one year of mandatory QA experience goes to review; mandatory professional QA experience over one year is rejected. Unfamiliar tools are not automatic exclusions. Senior/lead/advanced support and QA automation roles are outside the target.
- Distinguish contractor work from customer-facing B2B experience; explicit Spain-compatible remote contractor roles receive a modest score boost. Verify eligibility and contract terms on original posting.
- Dashboard includes company grouping, category/location/workplace/source/status filters, source breakdown, review/rejection evidence, CV variant recommendations, application tracker and decision export/import. Personal statuses (saved, consider, applied, dismissed) are browser-local, not synced. Tracked entries can survive disappearance from search results.
- Source-provided descriptions are sanitized plain text capped at 12,000 characters, disclosed on demand. Indexed descriptions may be excerpts. Public redistribution rights require verification.

## Latest implemented change: availability and relevance
- [f66124c](https://github.com/catcherz/job-radar/commit/f66124c4255ac21b9380212673efe310e8262338): Jooble URL screening, alternative-link preference, bounded HTTP checks, explicit Galician and operational logistics exclusions, offline quality gate and regression tests.
- [79b6d78](https://github.com/catcherz/job-radar/commit/79b6d784635a27a7a92c43339542b244cf450c30): preserves prior review evidence and hides the Open full vacancy action inside descriptions when code is Vacancy unavailable.
- The push workflow for 79b6d78 reported completed/success (Deploy site (no search)). The configured workflow includes collector and UI tests. No independent local test execution or production regression test was performed during this handover.
- Current next step: verify published behavior and the next search snapshot; do not reimplement the existing fix without evidence of a regression.

See [DECISIONS.md](DECISIONS.md) for rule rationale and [BACKLOG.md](BACKLOG.md) for open verification tasks.

## Subsequent screening change (2026-12-12)
A reported Tecnoempleo listing, La Casa del PC — Tecnico de soporte, had score 77 in the existing snapshot despite infrastructure-focused qualifications (ASIR, servers, networks and hardware). Added `Hardware / infrastructure mismatch` screening for explicit hardware/infrastructure roles and generic support roles with strong contextual evidence. Keep incidental hardware/ASIR mentions and software/product support eligible. See D10 and backlog; production verification pending.

## Vacancy card clarity (2026-12-12)
Matched company groups show the highest Estimated fit first and disclose remaining vacancies in descending score order, with hidden fresh count. Audit grouping retains its existing priority behavior. Card labels distinguish work format, career track, detected keywords and latest-search New status. Scoring and collection are unchanged. Browser and deployment verification pending.

## Unified vacancy layout (2026-12-12)
Shared job header across matched, audit and tracker views: company first, New above title, separate location, vertical work format/relocation/contract statuses, CV and date metadata. Company groups have one enclosing card with company identity, additional vacancies and named expand/collapse footer. Matched groups use descending fit; audit retains existing priority order and bounded lazy batches. UI-only change; verification pending.

## Aggregator identity and Trabajo.org availability
Treat exact aggregator-only company labels (JobLeads, Jooble, Trabajo.org) as unknown employers for display and grouping, retaining raw data/IDs. Extend bounded Jooble URL checker to Trabajo.org using the same total 20 HTTP request budget. Reported unavailable exact Trabajo.org path is screened offline; other unchecked/reachable Trabajo.org-only links go to review. Verification pending.

## Hospitality operations screening
Exclude hotel/tourist accommodation operational and property maintenance roles when title and sector evidence indicate on-site property services, not simply because hospitality is mentioned. Preserve technical/software support for hotels and generic customer support without property-operations evidence. Applies during collection and offline snapshot build. Tests added; verification pending.

## Private shared workspace (Supabase, setup pending)
Public static site supports optional email/password sign-in and a private allowlisted shared workspace. SQL setup: `supabase/setup.sql`. Signed-out local records remain separate; explicit import avoids overwriting existing workspace records. Notes added to decision storage, including note-only entries. Sync uses revision-guarded updates, per-record three-way merge and explicit same-record conflict resolution. Polls while visible; local unsynced cache per account. Auth session is tab-session scoped. Deployment, real database/RLS and multi-device verification pending.

## Multiple notes and manual work format
Shared records now store multiple note IDs with author account email and timestamps; legacy single notes migrate with unknown author. Independent notes merge by ID, with edit/delete available for own notes in UI. Manual workplace overrides are private, separate from detected format and used in filters/CSV; reset restores detection. No SQL change needed. Browser/live verification pending.

## Active queue, company progress and dismissal feedback
Applied/dismissed entries leave recommendations; saved/considered stay. Separate dismissed archive and saved/consider/applied application tabs. Company progress and confirmed bulk dismissal/exclusion, with private reversible company suppression in UI. Dismissal events survive restore and sync; SQL migration `supabase/dismissals.sql` logs them into a private append-only table via workspace update trigger. SQL and CI/live verification pending.

## Already applied (2b70cd1)
Single and bulk dismissal reason. Reapply supabase/dismissals.sql for existing installations. Local DOM simulation passed for two jobs after reload. Chromium launch blocked by macOS sandbox.

## Status transition fix
Build replacement decision records before deleting old ones, preserve the existing record key, and ignore stale aliases in lookups. Covers note-only to dismissed/considered/applied and avoids losing note content during a failed transition. Browser regression verification pending.

## Application default, dashboard shortcuts and legacy cleanup
Applied is first and default when opening My Applications. Dashboard stat tiles are buttons: all active, new, strong (80+), applied; matching shortcuts reset other filters. Legacy notes (id legacy, no author) can be deleted individually or in Settings with confirmation; cleanup only affects the active local/shared workspace, retaining authored notes and decisions. No SQL change. Verification pending.

## Administrative sector screening
Exclude administrative customer service when duties explicitly involve utility connections plus contracts/billing, or hotel accommodation operations. Do not infer the industry solely from a title or exclude generic customer support or software support. Jobbydoo is treated as an aggregator label rather than a confirmed employer. Regression: Administrativo/a de Atención al Cliente y Contratación | Tavernes de la Valldigna y Xeraco. Applies offline and to future collection. CI pending.

## Spanish support duties (9f850ff)
Collection and offline builds screen Spanish support duties. Python 3.12 passed 66 tests and build_site.py on the 571a02d snapshot. Matches changed from 42 to 40 and review from 81 to 83. Rejected stayed at 6159. Deployment unverified.

## Joint language and development requirements (497713f)
Collection and offline builds check paired fluency and mandatory developer experience before ranking. On the 3f527f9 snapshot the build produced 27 matches, 78 review and 6177 rejected. All 68 Python tests passed locally. No new search was run.

## Session persistence (7b5730d)
Restore saved Supabase sessions on the same origin and browser profile. Signed-out visits open a dismissible login dialog. Local build and 68 unit tests passed. Browser verification runs on push.

## Indexed listing checks (99077ff)
The 13 December audit tested 30 recommendation URLs. Offline build results were 23 matches, 89 review and 5904 rejected. All 72 Python tests passed. link_audit.json is scoped to the audited snapshot timestamp and URL.

## Shared manual matches (8dd55ea)
Review approvals use the private decision record. Local move, reload, filtering and reversal passed in a DOM simulation. 72 Python tests and the build passed. Browser tests include two users with a simulated shared backend.

## Partial results and recovery (1899630)
The 14 December Asturias query timed out in run 66. recovery.json contains missing public candidates from the preceding search, rechecked within the public request budget and scoped to the affected timestamp. The next collection carries forward eligible records automatically. Build and 75 unit tests passed. Local Chromium launch blocked, browser checks run in Actions.

## Company dismissal scope (2022776)
Use the displayed company group for a single queue. A local simulation on d4ca2e9 preserved all six Jobgether matches when dismissing 98 review rows and vice versa. Build and 75 unit tests passed locally. Chromium runs in CI.

### Checkbox selection (a64802a)
Selection stays in memory in one queue, across expanded groups and pagination. The existing dismissal dialog writes a separate history event per posting with the same feedback. Local checks passed for 75 unit tests, the snapshot build and simulated DOM interactions in both queues. Local Chromium launch was blocked by macOS, so check the push workflow for the Playwright result.

### Page selection and batch approval (6298e72)
Selection now stays on the current page. Review pages contain up to 30 companies when grouped, including all their filtered postings. Batch approval writes manualMatch per posting through the existing workspace sync. Local build and 75 unit tests passed. A DOM simulation moved 143 of 144 postings and a separate reload fixture retained all 30 approvals. Local Chromium launch was denied by macOS, so verify Playwright in the deployment workflow.
