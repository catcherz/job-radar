# Job Radar

An English-language job dashboard for support, QA and junior developer roles in Spain and Europe. No candidate name, CV or contact details are published.

## Deployment
In Settings → Pages, select GitHub Actions as the source. Then open Actions → Refresh and publish job radar → Run workflow. The site refreshes daily. No API keys are needed.

## Local use
Run `python collect.py` using Python 3.10+ and internet access, then open `site/index.html`. Saved and applied statuses are browser-local. Fit scores are heuristic, not hiring probabilities. Always check employer eligibility. Automated feeds: Remotive and Arbeitnow; other boards are manual search links.
