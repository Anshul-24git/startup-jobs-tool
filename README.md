# Startup Jobs Tool (Local)

Fetch US-based software/startup roles from public ATS APIs, dedupe on each run, email a digest, and serve a local dashboard.

## What it does
- Pulls startup list (YC public API seed + optional CSV).
- Detects ATS job boards (Greenhouse, Lever, Ashby).
- Fetches jobs via public APIs.
- Filters US-only roles and target titles.
- Dedupes across runs (SQLite).
- Sends an email digest and updates a local dashboard.

## Quick start
1. Create a virtual environment and install deps:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Create a `.env` from `.env.example` and fill in Gmail app password.

3. Run a pull:

```bash
python run.py
```

4. Start the dashboard:

```bash
python dashboard.py
```

Dashboard will be available at `http://127.0.0.1:8001`.

## Optional: add more startups
Create `startup_sources.csv` with:

```
company_name,job_board_url
Acme,https://jobs.lever.co/acme
```

This list is merged with the YC seed.

## Crawling job boards
The tool can optionally crawl company websites to discover ATS job boards (Greenhouse/Lever/Ashby). Configure:

```
CRAWL_ENABLED=1
CRAWL_LIMIT=0
CRAWL_DELAY=0.5
```

## Public-safe push checklist
1. Keep secrets only in `.env` (never commit `.env`).
2. Keep sample values only in `.env.example`.
3. Run a quick secret scan before commit:

```bash
grep -RIn "API_KEY\\|SECRET\\|TOKEN\\|PASSWORD\\|smtp_pass\\|@gmail.com" . --exclude-dir=.venv --exclude=.env
```
