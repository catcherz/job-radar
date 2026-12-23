# Job Radar

An English-language job dashboard for support, QA and junior developer roles in Spain and Europe. No candidate name, CV or contact details are published.

## Deployment
In Settings → Pages, select GitHub Actions as the source. Then open Actions → Refresh and publish job radar → Run workflow. The site refreshes daily. No API keys are needed.

## Local use
Run `python collect.py` using Python 3.10+ and internet access, then open `site/index.html`. Saved and applied statuses are browser-local. Fit scores are heuristic, not hiring probabilities. Always check employer eligibility. Automated feeds: Remotive and Arbeitnow; other boards are manual search links.

## LinkedIn, Indeed and InfoJobs discovery
The optional Google Jobs search provider discovers public indexed links from these portals, not direct portal APIs. Create a SerpApi account and store its key in Settings → Secrets and variables → Actions → New repository secret named `SERPAPI_KEY`. Do not commit the key. Six planned requests and at most one timeout retry per search (up to 217 requests in a 31-day month at one search per day). A timed-out request may still count toward quota. Confirm current quota and usage terms before enabling. No full job descriptions are published by this integration; confirm open status and eligibility on the original portal. Direct search shortcuts remain available without a key. Coverage is not guaranteed. The InfoJobs API specifically restricts aggregator use; no direct InfoJobs API calls are made.

## Search schedule and manual refresh
Code pushes deploy the interface using the existing search snapshot; they do not call job APIs. The primary search runs at 09:17 Europe/Madrid. The 10:17 backup only collects if no search started at or after 09:17 has saved results that day. Both scheduled runs read the latest main snapshot after acquiring the workflow concurrency lock. A saved search can be published again without querying providers. Manual dispatch always runs a new search. The dashboard's Start new search link opens the workflow page; a repository user with write access must select Run workflow. Refresh data reloads the published snapshot without spending search quota. Last search displays the search timestamp, not the deployment timestamp. Skill and language keyword signals in otherwise relevant vacancies are routed to human review; these are not definitive mandatory-requirement determinations.

## Customer Support search priority
The daily Google Jobs search plans six queries: three customer-service searches (remote, general, and rotating English/Portuguese terms), one Asturias technical-support search, one rotating technical-support query, and one alternating junior QA/Java query. Customer-facing support roles receive a higher baseline fit score than technical support. Other feeds still search all configured tracks every day. New Spanish query variants are experimental until actual results are checked.

## B2B / contractor opportunities
Explicit contractor or freelance wording is tagged separately from customer-facing B2B experience. Spain-compatible remote contractor roles receive a modest fit boost. International eligibility and actual contract/invoicing terms still require confirmation. Two experimental Spanish contractor queries rotate within the existing six-request daily budget; ordinary employment remains eligible.

## Vacancy descriptions
The collector retains source-provided descriptions as sanitized plain text, capped at 12,000 characters per listing. The dashboard renders them only when a Job description disclosure is opened. Indexed listings may contain only an excerpt. No separate scraping or additional API requests are made. Older snapshots may not contain descriptions; tracked applications display the current matching description when available, rather than storing long texts in browser decision backups. The public snapshot is accessible to anyone; verify source redistribution conditions before enabling or expanding external content sharing.

## Availability and relevance checks
Jooble application URLs are ranked below other application links. Known closed or generic Jooble search URLs are rejected. For Jooble-only potentially relevant listings, the collector makes at most 20 public HTTP requests per search, follows only Jooble redirects, stops on access blocks/rate limits, and routes unresolved or merely reachable pages to human verification rather than assuming a live vacancy. A deployment also applies an offline quality gate to older snapshots without making network calls or spending search quota. Explicit mandatory Galician and operational logistics/parcel customer-service titles are excluded; technical support for logistics software remains eligible. Source breakdown reflects the original collection counts, before offline quality updates.

## Project handover and AI-assisted development
- [AGENTS.md](AGENTS.md): working instructions for future development sessions.
- [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md): current product, architecture and verified state.
- [DECISIONS.md](DECISIONS.md): technical and screening decisions.
- [BACKLOG.md](BACKLOG.md): verification tasks, proposed improvements and historical-context recovery.

These documents are a provisional reconstruction as of 2026-12-12. Keep them up to date; never publish private conversation archives or candidate details.

## Hardware and infrastructure scope
Explicit hardware repair, physical IT equipment support and infrastructure/network administration roles are outside the target. Generic support titles are excluded only when strong contextual evidence indicates infrastructure duties (e.g. ASIR plus multiple equipment/infrastructure signals). Incidental hardware knowledge or ASIR alone is insufficient; application/software/product support remains eligible. The rule applies to collection and offline snapshot screening.

## Sign-in on trusted devices
The login dialog opens when signed out. Close it to use local mode. The dashboard stores Supabase session tokens in browser local storage so it can restore access after a restart. Sign out before leaving a shared device. Clearing site data, private browsing or server-side revocation may require signing in again.

## Indexed vacancy URLs
A shared budget of 20 public page requests per search covers Jooble, Trabajo.org and additional approved listing hosts. New indexed checks use the original heading and removal notices. Blocked requests, uncertain titles, unsupported indexed hosts and exhausted budgets lead to manual review. Employer board feeds remain separate. Always confirm application availability on the original site.

## Hand off a verified listing
In Needs Human Verification, check the original posting and choose Move to Matched. The other member can filter Matched Jobs by Manually verified only and mark the vacancy applied after submitting. Both members must sign in to the same workspace to share decisions. Return to review reverses the move while the listing is still in the review feed. Approvals preserve the original link and basic details even after the public retention window. Confirm availability before applying.

## Missing results
A partial search lists failed queries and unavailable sources. Google Jobs retries one timeout per run. Previously matched or review listings missing from the new search remain for up to 14 days from their last actual sighting, subject to availability checks. They do not count as new. Uncertain listings go to review. After that window, manually approved cards can still appear in the private workspace until applied, dismissed or withdrawn. They are not continuously checked after leaving the public results. A confirmed unavailable URL suppresses the retained card.

## Dismiss a company group
In Matched Jobs or Needs Human Verification, group by company and choose Actions → Dismiss all current vacancies. The dialog shows the tab and count. This includes collapsed rows in the filtered group. Manually verified jobs belong to Matched Jobs. Company exclusion remains a separate workspace-wide action.

### Dismiss selected vacancies
In Matched Jobs or Needs Human Verification, check the boxes beside any job titles, including vacancies from different companies. Choose **Dismiss selected**, enter a shared reason and optional comment, then confirm. Cancel keeps your selection. Clear removes the checks. Changing tabs clears the selection and filtering removes hidden selections. Restore individual postings from Dismissed Jobs.

### Select a page and approve vacancies
Use **Select all** above either queue to check the current filtered page, including hidden vacancies in company groups. Uncheck any exceptions. The dash indicates a partial selection. Changing pages clears the checks. Matched Jobs shows all filtered results on one page.

In Needs Human Verification, choose **Move to Matched** and confirm the count after reviewing the selected vacancies. Signed-in teammates can then find them in Matched Jobs. Local mode keeps approvals on this browser. Use **Return to review** on an individual card to reverse an approval.
