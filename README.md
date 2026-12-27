# cime-feed

Git-backed security intelligence feed. GitHub Actions ingests twice a day; your machine only serves.

```sh
git pull && ./serve.sh   # http://localhost:9000
```

Needs Node.js 22+ and npm. No local scraping or daemons.

## GitHub setup

1. Create a repository and push this folder to its default branch.
2. Settings → Actions → General → Workflow permissions: **Read and write**.
3. Actions → `ingest` → **Run workflow** once. It then runs at 06:17 and 18:17 UTC.

`GITHUB_TOKEN` is provided automatically. GitHub disables schedules in public repositories
after 60 days without activity, and a protected default branch will reject the bot's push.

## GitHub Pages

Settings → Pages → Build and deployment → Source: **GitHub Actions**, then run the `pages`
workflow once. It redeploys on every push to `main` and after each successful `ingest`.
The site is at `https://<user>.github.io/<repo>/` and is **public**.

## Adding a domain

Add `config/domains/<name>.yaml`, modelled on `frontend.yaml`. No code changes are needed.
`priority` sets which domain picks first (lower wins).
A URL is stored once, so it belongs to the first domain that accepts it.

## Development

```sh
python3 -m venv .venv && .venv/bin/pip install -e './pipeline[test]'
.venv/bin/pytest -q pipeline
.venv/bin/python -m cime_feed.cli run --limit 15   # --limit: new items per source
```

## Storage

`data/<domain>/YYYY-MM.jsonl` holds one item per line, filed by publication month (UTC).
`data/status.json` records the last run. The site's `index.json` (vulnerabilities) and `news.json` (News section, `data/news/`) are generated at build time.
`keep_months` in the domain config deletes older month files; Git history still has them.
