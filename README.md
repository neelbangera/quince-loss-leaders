<div align="center">

# Quince Ledger

**What Quince charges, next to what Quince says it costs.**<br>
About 5,000 styles, ranked and checked daily.

[![Open the site](https://img.shields.io/badge/Open_the_site-2F5C8F?style=for-the-badge)](https://neelbangera.github.io/quince-loss-leaders/)

[![Daily update](https://img.shields.io/github/actions/workflow/status/neelbangera/quince-loss-leaders/update-site.yml?label=daily%20update)](https://github.com/neelbangera/quince-loss-leaders/actions/workflows/update-site.yml)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Nuxt](https://img.shields.io/badge/Nuxt-00DC82?logo=nuxt&logoColor=white)
[![MIT license](https://img.shields.io/badge/license-MIT-555)](LICENSE)

[What you can do](#what-you-can-do) · [Reading the numbers](#reading-the-numbers) · [How it works](#how-it-works) · [Run it yourself](#run-it-yourself)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/home-dark.png">
  <img src="docs/images/home-light.png" alt="The Quince Ledger home page, listing products priced below their reported cost">
</picture>

<sub>The live site on December 23, 2026.</sub>

</div>

Quince prints a cost breakdown on its product pages: materials, crafting, freight, duties and more. A few products sell for *less* than that total. Quince Ledger reads the breakdowns, finds those products, and keeps a history of every price and cost.

## What you can do

- **Find what's priced below cost**, sorted by how far below.
- **Browse everything else** by department and category, or search by name.
- **See where the money goes**, from materials to freight, for each color and size.
- **Follow changes over time**, with the amount before and after each one.
- **Share what you find.** Filters and sorting are saved in the link.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/sheet-dark.png">
  <img src="docs/images/sheet-light.png" alt="An oak stool that costs Quince $452.46 and sells for $300, with its reported costs drawn as a bar">
</picture>

<div align="center"><sub>This stool sells for $300. Quince reports it costs $452.46, mostly freight. Captured December 23, 2026.</sub></div>

## Reading the numbers

```text
spread = selling price − the total cost Quince reports
```

A negative spread means a product sells for less than its reported cost. It doesn't prove Quince loses money on it, and a positive one doesn't prove a profit: the breakdown leaves out marketing, returns, support and overhead. Products with missing or inconsistent costs aren't ranked. The site's [method page](https://neelbangera.github.io/quince-loss-leaders/method) has the details.

## How it works

```mermaid
flowchart LR
    Pages[Product pages] --> Crawler --> Parser --> DB[(SQLite)]
    DB --> Export[JSON files] --> Site[Nuxt site on GitHub Pages]
    DB --> API[Local API] --> Dev[Local dashboard]
```

A GitHub Actions job runs once a day. It crawls the product sitemap, checks that enough pages parsed cleanly, adds the new prices to the history, and publishes the site. The crawler follows `robots.txt`, limits its request rate, and stops if it meets a CAPTCHA.

## Run it yourself

The Python side has no dependencies. Try it on the sample pages:

```sh
git clone --depth 1 https://github.com/neelbangera/quince-loss-leaders.git
cd quince-loss-leaders
python3 -m quince_loss_leaders --input-dir fixtures --database /tmp/quince-example.sqlite3
python3 -m unittest discover -s tests
```

To run the dashboard with the published data, use Node 22.19 or newer:

```sh
cd web
npm install
NUXT_PUBLIC_STATIC_DATA_BASE=./data npm run dev
```

Then open `http://localhost:3000`.

The [developer guide](docs/GUIDE.md) covers the crawler, API, exports and database.

<div align="center">
<br>
<sub>Quince Ledger is an independent project, not affiliated with Quince. Product photos belong to Quince.</sub>
</div>
