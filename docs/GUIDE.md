# Developer guide

The full reference for the crawler, parser, API, exporter and dashboard. For what the project is, see the [README](../README.md).


Script-first tooling for parsing authorized local snapshots of Quince product
pages and ranking products whose reported unit spread is negative.

The project deliberately separates acquisition from parsing. It does not fetch
Quince URLs. Put pages that you are authorized to analyze in `data/pages/`, or
use the included synthetic fixtures while developing the parser.

## What the first version measures

The primary metric is a disclosed unit spread:

```text
unit spread = Quince selling price - Quince-reported total cost
```

This is not a claim of net profit. The site-level cost breakdown may not cover
every expense such as marketing, returns, support, overhead, or inventory
losses. The CLI only ranks observations with a complete, internally consistent
price and cost breakdown. All-zero cost blocks are treated as missing data.

## Run the example

No third-party packages are required:

```bash
python3 -m unittest discover -s tests -v
python3 -m quince_loss_leaders --input-dir fixtures --database /tmp/quince-example.sqlite3
```

The example prints the synthetic product with a negative reported spread. The
database stores both the current observation and its component cost lines.

## Analyze local page snapshots

```bash
mkdir -p data/pages
# Place authorized .html snapshots in data/pages/
python3 -m quince_loss_leaders \
  --input-dir data/pages \
  --database data/quince.sqlite3
```

Other output formats:

```bash
python3 -m quince_loss_leaders --input-dir data/pages --format json
python3 -m quince_loss_leaders --input-dir data/pages --format csv > losses.csv
```

`--include-partial` is available for parser debugging, but should not be used
for a public ranking until the warnings have been reviewed.

## Read stored crawl results

Use `--database-only` to report from an existing crawl database without
re-parsing snapshots:

```bash
python3 -m quince_loss_leaders \
  --database-only \
  --database data/quince-us.sqlite3 \
  --view losses \
  --limit 25
```

The other views are `--view profit` for positive disclosed spreads and
`--view all` for the complete ranking. Use `--format json` or `--format csv`
for data destined for a UI; use `--limit 0` to export every row.

## Authorized crawler

The crawler is a separate acquisition layer. It requires an explicit
`--authorized` flag, an exact host allowlist, and either seed pages or an
approved sitemap. It follows same-host HTML links, saves immutable HTML
snapshots, and sends product pages through the existing parser and database.

Example with an authorized source:

```bash
python3 -m quince_loss_leaders.crawler_cli \
  --authorized \
  --allowed-host www.example.com \
  --seed https://www.example.com/catalog \
  --sitemap https://www.example.com/approved-sitemap.xml \
  --snapshot-dir data/pages \
  --database data/quince.sqlite3 \
  --max-pages 500 \
  --max-depth 2 \
  --delay-seconds 1.5
```

The crawler respects `robots.txt`, uses a descriptive user agent, limits
response size and page count, and records 401/403/429/503 responses as blocked.
It stops when a challenge/CAPTCHA page is detected. It intentionally has no
proxy rotation, stealth behavior, CAPTCHA bypass, or access-control evasion.

Only pages with structured product identity (a product JSON-LD record or SKU)
are saved as observations. Pages with a recognized product but incomplete
pricing are retained for diagnostics and reported separately from rankable
observations. The crawl report includes sitemap/page counts, parse-status
counts, blocked/error URLs, and whether `--max-pages` truncated the queue.
Use `--fail-on-truncation`, `--min-rankable-observations`, and
`--min-rankable-ratio` for automated runs. The crawler defaults to the API's
`QUINCE_DATABASE` value or `data/quince-us.sqlite3`; the scheduled workflow
uses a temporary database and enables all three checks. `--concurrency` allows
slow responses to overlap, while `--delay-seconds` remains a shared minimum
interval between request starts; the scheduled run uses four workers and a
0.25-second interval.

The installed console command is also available after packaging:

```bash
quince-crawl --help
```

## Dashboard (Vue + Nuxt)

The first website UI lives in `web/`. It reads the stored rankings through a
small read-only Python API, so the crawler and the browser remain separate
processes.

Start the API from the repository root in one terminal:

```bash
python3 -m quince_loss_leaders.api \
  --database data/quince-us.sqlite3 \
  --host 127.0.0.1 \
  --port 8877
```

The API defaults to `data/quince-us.sqlite3`; set `QUINCE_DATABASE` to use a
different catalog. It opens the database read-only, waits briefly through
SQLite writer locks, and refuses to start when the database is missing or has
no rankable observations. `/api/health` reports the database path, observation
counts, latest capture time, and rankable variant count.

Then start Nuxt in a second terminal:

```bash
cd web
npm install
npm run dev
```

Open `http://localhost:3000`. The dashboard supports loss leaders, positive
spread drivers, the full ranking, search, inferred department/category
filters, sorting, and product-level price/cost history. Click a product
name or row to open its history. Set `NUXT_PUBLIC_API_BASE` if the API is
running at a different address.

Ranking rows group variants under the same parent product only when their
current selling price matches. Different price tiers stay separate. When
disclosed production costs differ within a same-price group, the row exposes
the metric range and the detail drawer keeps each color/size history separate.

The detail drawer carries a change ledger, and marks on its cost and price bars
where each stood before the last change. The ledger
lists the moves between consecutive captures — the listed price, each disclosed
cost line, and the resulting spread — with the amount on either side of every
move, so a change can be read without inferring it from two figures. Captures
where nothing moved are counted rather than listed. The `/method` page documents
the disclosure basis, the display-group counting rules and classifications, the
identity rules, the fee guardrail, and the limits of the analysis.

To run the same dashboard from static JSON instead of the Python API, export
the data into `web/public/data`, then start Nuxt with
`NUXT_PUBLIC_STATIC_DATA_BASE=./data`. In that mode the full ranking is loaded
once and filtering, sorting, and history-file requests stay in the browser.

The current Nuxt release recommends Node 22.19 or newer. The app builds on the
local Node 22.16 installation with an engine warning, but upgrading Node is
recommended before deploying it.

The API endpoints currently include:

- `GET /api/health`
- `GET /api/rankings?view=losses|profit|all`
- `GET /api/facets`
- `GET /api/product?product_key=...&variant_key=...` for chronological observations and summary analytics

`GET /api/rankings` reports `generatedAt` for when the payload was built and
`latestCapturedAt` for the newest observation behind it. The dashboard's
"Last capture" stamp shows the latter: a capture time, not a build time.

Ranking filters are query parameters so they can later be shared in URLs or
connected to saved searches without changing the storage model. The dashboard
also offers an image-card view when the crawl captured a product image, and
keeps the primary image in each ranking/history export for static hosting.

## Export historical data for a static site

The dashboard can also consume an export generated from the retained SQLite
observations. The exporter writes `rankings.json`, a small history manifest,
and one history file per product/variant, so a static UI can load only the
history for the product a user opens:

```bash
python3 -m quince_loss_leaders.history \
  --database data/quince-us.sqlite3 \
  --output-dir web/public/data
```

Run it with the default merge behavior after each crawl. A new temporary crawl
database can be merged into an existing export; products not present in that
run remain in the manifest. Use `--replace` when rebuilding the export from a
complete database. The installed console command is also available:

```bash
quince-history --help
```

`quince-static-data` is an alias for the same exporter.

The scheduled GitHub Actions workflow in `.github/workflows/update-site.yml`
crawls the authorized sitemap, merges the new observations into these JSON
files, commits changed data, and deploys the generated Nuxt site to GitHub
Pages. Enable GitHub Pages with **GitHub Actions** as its source once in the
repository settings.

## Storage design

SQLite keeps the MVP simple, but the schema already separates:

- products and variants
- immutable source snapshots
- time-stamped observations
- normalized cost lines
- derived metrics and calculation versions
- parser issues and confidence

That makes later additions such as ratings, availability, benchmark prices,
returns, demand signals, historical charts, and category-level aggregation
additive rather than a rewrite of the core model.

Every accepted crawl is appended to `observations` with its capture time;
existing observations are not overwritten. `Repository.rankings()` intentionally
returns only the latest complete row for the current ranking screens, while
`Repository.historical_observations()` returns the retained observations in
chronological order. `quince-history` turns that time series into mergeable
static JSON, allowing GitHub Pages to serve history without a production
database.
