# PROJECT SPECIFICATION: `cime-feed` (Extensible CI-Driven Security Intelligence)

## 1. SYSTEM ARCHITECTURE & MANDATE
Build `cime-feed`, a Git-backed, zero-local-compute security intelligence platform designed with **domain extensibility** in mind—starting with the `frontend` vertical while structuring storage, collectors, and UI filters so future domains (`backend`, `web3`, `windows`, etc.) plug in cleanly without schema migrations:

1. **Compute Plane (GitHub Actions CI):** Runs twice daily (morning & night UTC) via `.github/workflows/ingest.yml`. Executes a Python 3.11+ pipeline that pulls vulnerabilities, bypass payloads, advisories, and misconfigurations, deduplicates them against Git-committed state, writes granularly partitioned JSON under `data/<domain>/YYYY-MM-DD/<category>.json` (currently `domain: frontend`), updates a unified master index (`data/index.json`), and commits directly back to the repository.
2. **Presentation Plane (React + Vite UI on `localhost:9000`):** A dark-mode security analyst dashboard reading `data/index.json` and `data/<domain>/YYYY-MM-DD/*.json`, featuring instant search, domain/category filtering, and full numbered pagination (`1, 2, 3 ... N`) across the entire archive.
3. **Local Execution (`serve.sh`):** A single bash command (`git pull && ./serve.sh`) that starts the server on `http://localhost:9000` with zero local scraping or background daemons.

### Repository Layout
```text
cime-feed/
├── CLAUDE.md
├── serve.sh                            # One-liner local launcher (`git pull` + serve on :9000)
├── .github/
│   └── workflows/
│       └── ingest.yml                  # Twice-daily cron (06:00 & 18:00 UTC) + auto-commit
├── config/
│   └── domains/
│       └── frontend.yaml               # Extensible per-domain config (sources, CWEs, categories)
├── pipeline/
│   ├── pyproject.toml
│   ├── src/
│   │   └── cime_feed/
│   │       ├── __init__.py
│   │       ├── state.py                # Canonical URL normalizer + `data/.seen_hashes.json`
│   │       ├── collectors/
│   │       │   ├── __init__.py
│   │       │   ├── ghsa.py             # GitHub Security Advisories (parameterized by ecosystem/CWEs)
│   │       │   └── rss.py              # Resilient RSS/Atom collector with timeout/error isolation
│   │       ├── classifier.py           # Config-driven taxonomy router -> domain & category slugs
│   │       ├── storage.py              # Granular partition writer (`data/<domain>/YYYY-MM-DD/<category>.json`)
│   │       └── cli.py                  # Entrypoint (`python -m cime_feed.cli run`)
│   └── tests/
│       ├── fixtures/
│       ├── test_state.py
│       ├── test_collectors.py
│       ├── test_classifier.py
│       └── test_e2e.py
├── data/                               # Extensible, Git-committed granular intelligence store
│   ├── .seen_hashes.json               # Global deduplication registry (SHA-256 of canonical URLs)
│   ├── index.json                      # Flat reverse-chronological manifest for search & pagination
│   └── frontend/                       # Active domain vertical (extensible to backend/, web3/, windows/, etc.)
│       └── YYYY-MM-DD/
│           ├── xss-dom.json
│           ├── browser-engine.json
│           ├── auth-cors-csrf.json
│           └── framework-npm.json
└── web/                                # React + Vite + Tailwind frontend
    ├── package.json
    ├── vite.config.ts                  # Configured for port 9000 + serving `/data` cleanly
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx                     # Search bar, dynamic domain/category filters, paginated feed
        ├── components/
        │   ├── BugCard.tsx             # Expandable card (title, domain/category badges, sanitized summary, link)
        │   └── Pagination.tsx          # Full numeric pagination: `1, 2, 3, 4, 5 ... 1000+` with page jump
        └── types.ts
```

## 2. TECHNICAL SPECIFICATIONS & INVARIANTS

### A. Extensible Python Ingestion & Granular Storage (`pipeline/`)
1. **Dependencies:** `httpx`, `feedparser`, `pyyaml`, `pytest`, `respx`.
2. **Extensibility by Design (Config-Driven):**
   - Load every `*.yaml` file in `config/domains/` dynamically (`frontend.yaml` active now). Adding a new domain later (e.g., `backend.yaml`, `web3.yaml`, `windows.yaml`) requires only dropping in a new YAML file—no core pipeline rewrites.
3. **Strict Deduplication (`state.py`):**
   - Canonicalize every URL before hashing: lowercase scheme/host, strip `utm_*`/`ref` query parameters, strip URL fragments (`#...`), and strip trailing slashes.
   - Compute `sha256(canonical_url.encode("utf-8")).hexdigest()`.
   - Load `data/.seen_hashes.json` (sorted JSON list of strings for clean Git diffs). Skip existing hashes, append new hashes, and save sorted on completion.
4. **Resilient Collectors (`collectors/`):**
   - **GHSA (`ghsa.py`):** Uses `GITHUB_TOKEN` (via `${{ secrets.GITHUB_TOKEN }}` in CI, with unauthenticated fallback locally) against GitHub GraphQL/REST Advisories API parameterized by the domain config's ecosystem (`NPM`) and client-side CWEs (`CWE-79`, `CWE-1321`, `CWE-352`, `CWE-601`, `CWE-346`, `CWE-94`, `CWE-1021`).
   - **RSS/Atom (`rss.py`):** Per-feed `try/except` isolation, 10s connect / 15s read timeout, custom User-Agent. Defaults in `frontend.yaml`: PortSwigger Research (`https://portswigger.net`), Chrome Releases (`https://googleblog.com`), WebKit Security (`https://webkit.org`), Mozilla Security (`https://mozilla.org`).
5. **Granular Partitioning (`classifier.py` & `storage.py`):**
   - Route matched `frontend` items into granular category slugs defined in `config/domains/frontend.yaml`:
     - `xss-dom` (XSS, DOM, DOMPurify, innerHTML, Prototype Pollution, Gadget)
     - `browser-engine` (Chrome, V8, WebKit, SpiderMonkey, Firefox, WebAssembly, Fetch)
     - `auth-cors-csrf` (CORS, CSP, SameSite, CSRF, OAuth, redirect_uri, postMessage, Cache Poisoning)
     - `framework-npm` (React, Next.js, Vue, Svelte, Angular, Vite, Webpack, NPM)
   - Whitelist trusted research feeds (like PortSwigger) so deep technical write-ups bypass strict keyword dropping.
   - Write items to `data/<domain>/YYYY-MM-DD/<category>.json` (merging cleanly with prior runs on the same date).
   - Update `data/index.json` sorted newest-first (`published_at` DESC), containing `{ id, hash, domain, date, category, title, source, url, tags, summary }` (HTML-stripped `summary`, max 320 chars).

### B. GitHub Actions CI (`.github/workflows/ingest.yml`)
- Trigger on `schedule`: `cron: '0 6,18 * * *'` (twice daily: morning & night UTC) AND `workflow_dispatch`.
- Permissions: `contents: write`.
- Steps: Checkout repo -> Setup Python 3.11 -> Install `pipeline/` -> Run `python -m cime_feed.cli run` with `GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}` -> Check `git status --porcelain data/` -> If changes exist, commit with message `chore(feed): ingest YYYY-MM-DD [skip ci]` and push.

### C. React Frontend & Local Server (`web/` & `serve.sh`)
1. **UI/UX (`web/src/`):**
   - Dark-mode security analyst aesthetic (crisp borders, monospace metadata badges, high contrast).
   - Dynamic filters derived from `data/index.json`: Instant live search input (across title, summary, source, tags), Domain selector (`All`, `frontend`, etc.—auto-populated as new domains appear in `data/`), Category filter tabs, and Date filter.
   - **Pagination (`Pagination.tsx`):** Full numeric pagination (`1, 2, 3, 4, 5 ... N`) with Previous/Next buttons, ellipsis truncation for large page counts (`1000+`), page size selector (`25`, `50`, `100`), and a direct "Go to page" input.
   - **Vite Config (`vite.config.ts`):** Bind server & preview port strictly to `9000` (`strictPort: true`), serving `/data/*` directly from the root `../data` directory.
2. **One-Line Local Launcher (`serve.sh`):**
   - Executable bash script (`chmod +x serve.sh`) that runs `git pull --rebase --autostash` (continuing gracefully if offline), builds `web` if needed, and serves the app on `http://localhost:9000`.
   - Document the local one-liner in `README.md`: `git pull && ./serve.sh`.

## 3. RECURSIVE BUILD & VERIFICATION PROTOCOL
Execute this loop autonomously until every check passes with zero errors:

1. **Scaffold & Implement:** Generate the complete repository (`pipeline/`, `web/`, `config/domains/frontend.yaml`, `.github/workflows/ingest.yml`, `serve.sh`, `README.md`).
2. **Backend Verification:**
   - Install `pipeline` in a virtual environment and run `pytest -v`.
   - Verify canonical URL deduplication, granular path creation (`data/frontend/YYYY-MM-DD/<category>.json`), same-day partition merging, and malformed RSS resilience.
   - Fix any failing tests until `pytest -v` passes 100%.
3. **Live Smoke Ingestion:**
   - Run `python -m cime_feed.cli run --limit 15` against live endpoints to populate initial data under `data/frontend/YYYY-MM-DD/` and `data/index.json`.
   - Inspect the generated JSON files to confirm valid schemas, clean HTML-stripped summaries, and accurate categorization.
4. **Frontend Build & End-to-End Server Verification:**
   - Run `npm install && npm run build` inside `web/` and fix any TypeScript or Vite bundling errors.
   - Start the server on port `9000` in the background, verify with `curl` that `http://localhost:9000/` returns HTTP 200 HTML and `http://localhost:9000/data/index.json` returns the populated JSON array, then stop the background test process.
5. **Final Output:** Present the verified directory tree, GitHub Actions setup steps, and the one-line local command (`git pull && ./serve.sh`) to launch `http://localhost:9000/`.

