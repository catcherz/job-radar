# Technical and product decisions

Reconstructed 2026-12-12 from current README, code, UI and recent commit diffs. Historical rationale not evidenced by those sources remains provisional. Update this log when a decision changes.

## D01 — Lightweight public architecture
Use Python collection and a static English GitHub Pages dashboard, with GitHub Actions scheduling/deployments. No server or user account is required for browser-local decisions. Do not publish personal information or secrets.

## D02 — Separate collection and deployment
Scheduled or authenticated manual searches spend collection quota. Pushes of configured code/UI files deploy the existing snapshot; offline quality screening can improve older data without network calls. Refresh data reloads the published results. Preserve the actual last-search timestamp.

## D03 — Bounded discovery
Use Remotive/Arbeitnow plus optional SerpApi indexed Google Jobs discovery, not direct portal APIs or unrestricted scraping. Six Google Jobs requests per search; prefer support searches and rotate other tracks/Spanish contractor terms. Keep manual portal shortcuts. Verify actual quotas and provider redistribution terms before expansion.

## D04 — Explainable relevance screening
Prioritize customer support, then relevant IT support, junior QA and junior developer tracks. Use deterministic heuristics and expose reasons/evidence. Do not present scores as probabilities. Ambiguous mandatory requirements or transferable experience go to Human Verification rather than automatic rejection.

## D05 — Geography and contract type
Distinguish remote eligibility from a search-query location. Track workplace format and relocation separately. Explicit freelance/contractor signals are not the same as B2B customer support experience. Do not exclude ordinary employment; verify international eligibility.

## D06 — Availability: Jooble
Implemented in [f66124c](https://github.com/catcherz/job-radar/commit/f66124c4255ac21b9380212673efe310e8262338).
- Prefer non-Jooble application links where available; alternative links are not themselves proof of vacancy availability.
- Reject known closed URLs/IDs, closedJob=true redirects, generic search URLs and HTTP 404/410.
- For Jooble-only otherwise relevant listings: max 20 HTTP requests per search, cache checks within run, follow only Jooble redirects, bounded redirect loop and timeout. Stop further checks on 401/403/429. Network failures, blocked or unchecked pages remain unverified.
- A 200 response means page reachable, not confirmed open. Remaining Jooble-only cases go to Human Verification.
- Apply offline quality gate to older matched/review rows at build time without consuming search quota. Source breakdown counts can still reflect original collection.

## D07 — Explicit language and sector mismatches
Implemented in f66124c. Reject explicit mandatory Galician (gallego/galego/Galician), not optional knowledge or merely a location in Galicia. Reject operational logistics/parcel/shipment customer service; preserve technical support of logistics software/SaaS.
Regression examples:
- TELEOPERADOR (H/M/X) DE ATENCION AL CLIENTE CON GALLEGO TURNO NOCTURNO TELETRABAJO -> Language requirement / Rejected.
- Gestor/A de Atención al Cliente | Sector Logístico -> Industry mismatch / Rejected.
- Technical Support for Logistics Software -> not excluded by the logistics rule.
- Jooble SearchResult?closedJob=True -> closed.

## D08 — Preserve screening evidence
[79b6d78](https://github.com/catcherz/job-radar/commit/79b6d784635a27a7a92c43339542b244cf450c30) preserves original review evidence across repeated offline quality gates and hides the description's Open full vacancy button for known unavailable vacancies.

## D09 — Descriptions and decisions
Retain source-provided sanitized text, capped at 12,000 characters; no extra scraping to obtain full descriptions. Store user decisions locally in the browser, allow backup/restore and preserve tracked applications when vacancies vanish. Avoid persisting long descriptions in decision backups. Check source content redistribution rights.

## D10 — Hardware and infrastructure are outside the target
Reject explicitly hardware/physical-equipment and infrastructure administration titles. For generic support titles, require evidence such as equipment repair, ASIR with multiple infrastructure signals, or infrastructure maintenance with multiple equipment/network/server signals. Do not reject merely because hardware, networks or ASIR appear in an otherwise relevant software support role. The new reason is Hardware / infrastructure mismatch and is applied at collection and offline build. Regression example: [La Casa del PC — Tecnico de soporte](https://www.tecnoempleo.com/tecnico-soporte-la-casa-del-pc/hardware-software/rf-a6101b39825203d78745). This is a career scope decision, not a judgment about whether the candidate can learn these skills.

## D11 — Vacancy card presentation
Show the highest-fit matched vacancy per company by default; disclose the remaining filtered vacancies with count and hidden fresh count. Keep review/rejected grouping unchanged. Label work format explicitly, separate career track from detected keywords and place New above the title. New means discovered in the latest search, not necessarily newly published. Do not change scoring.

## D12 — Unified company and vacancy layout
Use a common company heading for grouped cards, separate location below title, vertical status tags in consistent order and separate New status above title. Expand additional vacancies inside the same company frame; identify the company in the toggle. Apply header across all vacancy views and group frame across grouped matched/review/rejected views; preserve audit ordering and lazy batches, filters, scores and decisions.

## D13 — Aggregator labels and Trabajo.org links
Do not group unrelated vacancies by a known aggregator name; retain source attribution and raw identity, without guessing employers. A user-reported unavailable Trabajo.org path is excluded unless an existing non-checked-provider alternative is available. Other Trabajo.org links require availability verification unless a specific closure is established. Use the existing shared request cap, stop on blocks, no external redirects, no additional paid API calls. Do not equate HTTP 200 with an open job.

## D14 — Hospitality operations mismatch
Operational hotel/apartment maintenance, front desk and property/guest services roles are outside the selected career focus. Use explicit property-service titles or operational title signals with hospitality context, preserve software/product/technical support roles and avoid excluding generic support solely by industry. Regression: Auxiliar de Operaciones / Mantenimiento y Atención al Cliente. Reason: Industry mismatch.

## D15 — Optional private workspace
Keep public job listings and signed-out local decisions. Authenticated allowlisted members share only their workspace records through Supabase RLS. No service keys or account details in Git. Use revision checks and three-way merge, explicit local import, conflict choices and local unsynced recovery. Notes are private and separate from the application status. Disable public registration in Supabase; members added manually by UID.

## D16 — Authored notes and manual workplace overrides
Keep legacy notes without invented authorship; attribute new notes to the signed-in account (email visible only to workspace members). Allow multiple notes, edit/delete own entries in UI, preserve independent notes in merge, and keep manual workplace override separate from detection. UI-only ownership controls are not database-enforced because members can update the shared JSON document. Original screening and relocation rules remain unchanged.

## D17 — Workflow and dismissal feedback
Manual dismissal is distinct from algorithm rejection. Hide processed vacancies from active matched/review queues, not other vacancies at the same employer. Show company progress, offer bulk dismiss and reversible workspace company exclusion (does not change collection). Store optional reason/comment with unique dismissal event; record in separate RLS-protected SQL table via trigger after workspace update. Undo/restore does not erase feedback history. Existing dismissals have no invented reason.

## D17a — Already applied (2b70cd1)
Store already_applied as dismissal feedback only. Bulk dismissal must not create application records.

## D18 — Dashboard navigation and legacy cleanup
Default application view is Applied, first in tab order. Make stat cards keyboard-accessible shortcuts with matching counts/filter presets. Allow explicit deletion of old unauthored legacy notes, without deleting authored notes, statuses, work overrides or dismissal events. Cleanup is opt-in and syncs using existing workspace data model.

## D19 — Administrative operations mismatch
Use concrete description evidence for administrative utilities or hotel operations rather than broad Atención al Cliente matching. Preserve generic support and software support. The reported Tavernes/Xeraco listing describes connections, ownership changes, contracts and billing; employer industry is not explicitly confirmed. Avoid claiming it is a hotel listing. Jobbydoo is not a verified employer for grouping.

## D20 — Spanish support duties (9f850ff)
Reject combined contract processing and payment operations with an administrative title or records work. Route mixed administration and potential public-facing promotion to review. Preserve ordinary support and technical product roles.

## D21 — Joint fluency and experienced developer roles (497713f)
Reject explicit joint fluency involving an unsupported language. Preserve optional wording and review alternatives. Developer titles with a mandatory minimum of three or more years in software or Java development are out of scope even when the title mentions support. Keep general professional experience separate from commercial QA experience.

## D22 — Remember workspace sessions (7b5730d)
Persist session tokens in local storage on trusted devices and migrate the previous tab session. Sign out on shared devices. Retry temporary failures and prompt for login on expired credentials. Keep local mode accessible.

## D23 — Morning search fallback (bbd0f39)
Use the Madrid search start timestamp from the committed snapshot for both 09:17 and 10:17 runs. Skip collection after a successful morning save even when the primary trigger arrives late. A manual search remains unconditional. 70 unit tests passed and the saved 13 December search suppressed a simulated retry.

## D24 — Indexed application links (99077ff)
The reported JobLeads ID is unavailable. For additional approved public hosts, compare the listing heading with the indexed title and look for removal notices. Route blocked, unsupported and ambiguous indexed links to review. A title match cannot guarantee that applications remain open. Share the existing 20-request budget.

## D25 — Review handoff (8dd55ea)
Scope approvals to posting URL or fallback identity, independently of status, notes and work format. Include current approved review listings in matches and hide them from review. Keep rejection and disappearance authoritative.

## D26 — Search continuity (1899630)
Allow one timeout retry across the six Google Jobs queries. Preserve earlier candidates for 14 days from last sighting. A manual match can retain a private card after the posting disappears, superseding D25 for missing results. Keep closed links out of the active queue. Private approvals remain in workspace decisions.

## D27 — Bulk dismissal (2022776)
Limit bulk dismissal to the filtered group in the selected tab. Recheck membership after confirmation. Separate new bulk decisions by posting and retain the existing reason and restore workflow.

## D28 — Selective bulk dismissal (a64802a)
Allow arbitrary postings across employers within a single queue. Clear the selection on workspace or tab changes and prune it to filtered results. Reuse D27 eligibility checks and protect unselected postings sharing a decision.

## D29 — Current page selection and handoff (6298e72)
Reset checks on page navigation. Include collapsed and lazily rendered listings in the page total. Revalidate the full selection after confirmation before saving approvals together. Stop the batch if a shared decision could overwrite another approval. Preserve notes and tracking status.
