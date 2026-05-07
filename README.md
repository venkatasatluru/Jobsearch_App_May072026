# LinkedIn Job Search App

Desktop Python app for running the Apify LinkedIn Jobs Scraper against these searches:

- Site Reliability Engineer
- Senior Manager
- Director
- Vice President
- Scrum Master

It searches `San Francisco, CA`, limits results to the last 24 hours, requests up to 50 jobs per title, and extracts:

- Job title
- Company name
- Location
- Seniority level
- Years of experience required

## Run

```bash
python3 /Users/atluru/Documents/Stocks/Venkata_Projects/PYTHON_LEARN/JOBSEARCH_APP/job_app.py
```

## Apify token

You do not need to edit `~/.jobsearch_app_config.json` by hand.

Use either of these one-time setup options:

```bash
python3 /Users/atluru/Documents/Stocks/Venkata_Projects/PYTHON_LEARN/JOBSEARCH_APP/job_app.py --set-token YOUR_APIFY_TOKEN
```

or double-click:

`/Users/atluru/Desktop/Set Apify Token.command`

The token is then saved locally at:

`~/.jobsearch_app_config.json`

The app also supports `APIFY_TOKEN` as an environment variable.

The app uses the equivalent Apify actor:

`igolaizola/linkedin-jobs-scraper`

## Export

Use the `Export CSV` button after a fetch completes.

## Scheduled runs

The app now supports unattended runs:

```bash
python3 /Users/atluru/Documents/Stocks/Venkata_Projects/PYTHON_LEARN/JOBSEARCH_APP/job_app.py --headless
```

I also added a macOS LaunchAgent at:

`/Users/atluru/Library/LaunchAgents/com.atluru.jobsearch-app.plist`

It is configured to run three times a day at:

- 9:00 AM
- 1:00 PM
- 5:00 PM

Generated CSV files are written to:

`~/Documents/JobSearchAppExports`

The newest snapshot is always copied to:

`~/Documents/JobSearchAppExports/linkedin_jobs_san_francisco_latest.csv`

## macOS setup

To recreate the desktop launchers and scheduler from this repo:

```bash
chmod +x /Users/atluru/Documents/Stocks/Venkata_Projects/PYTHON_LEARN/JOBSEARCH_APP/install_macos_integration.sh
/Users/atluru/Documents/Stocks/Venkata_Projects/PYTHON_LEARN/JOBSEARCH_APP/install_macos_integration.sh
```
