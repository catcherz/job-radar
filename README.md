# Job Radar

An English-language job dashboard for support, QA and junior developer roles in Spain and Europe. No candidate name, CV or contact details are published.

## Deployment
In Settings → Pages, select GitHub Actions as the source. Then open Actions → Refresh and publish job radar → Run workflow. The site refreshes daily. No API keys are needed.

## Local use
Run `python collect.py` using Python 3.10+ and internet access, then open `site/index.html`. Saved and applied statuses are browser-local. Fit scores are heuristic, not hiring probabilities. Always check employer eligibility. Automated feeds: Remotive and Arbeitnow; other boards are manual search links.

## LinkedIn, Indeed and InfoJobs discovery
The optional Google Jobs search provider discovers public indexed links from these portals, not direct portal APIs. Create a SerpApi account and store its key in Settings → Secrets and variables → Actions → New repository secret named `SERPAPI_KEY`. Do not commit the key. Six search requests per daily run (up to 186 in a 31-day month, excluding manual or code-triggered refreshes). Confirm current quota and usage terms before enabling. No full job descriptions are published by this integration; confirm open status and eligibility on the original portal. Direct search shortcuts remain available without a key. Coverage is not guaranteed. The InfoJobs API specifically restricts aggregator use; no direct InfoJobs API calls are made.
