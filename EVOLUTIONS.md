# Evolutions

Possible future evolutions of the pipeline. Nothing here is decided or implemented.
Each entry records an alternative that was considered, so it can be picked up later.
The current, agreed behaviour is always the one described in [AGENTS.md](AGENTS.md).

---

## E1. Snapshot identity when the data is pulled more than once per UTC day

### Current behaviour (decided, option c)
- The `snapshot_id` is the **UTC date only** (`YYYYMMDD`, e.g. `20261129`).
- A second run on the same UTC day **deletes that day's snapshot folder at the start** (after
  reading `universe.csv`, `_manifest.json` first) and writes a full new snapshot into it.
  The folder, the manifest and `universe.csv` therefore always describe the same run.
- Run logs and failed-tickers reports keep the **date and time** of the run in their names,
  so a rerun never overwrites the logs of an earlier run.
- Known risk (accepted): once a rerun starts, the earlier COMPLETE snapshot of that day is
  gone. If the rerun fails, that day has no usable snapshot until a rerun succeeds. The logs
  show what failed, but they cannot restore the deleted data.

### Option a: date and time id, delete step at the end of the run
How pulling the data would work:
1. The `snapshot_id` is the UTC **start date and time** of the run (`YYYYMMDDTHHMMSSZ`), so
   every run writes into its own new folder.
2. The run downloads and saves every active ticker, exactly as today.
3. The manifest is set to `COMPLETE` or `INCOMPLETE`.
4. **Only at the very end**, the run deletes every **other** snapshot folder from the same
   UTC day (permanent delete). If Windows blocks the delete (file open elsewhere), it logs
   an error and does not crash.

- Benefit: the earlier snapshot of the day survives if the new run crashes, because the
  delete happens last. Only one snapshot per day remains on disk after a successful run.
- Cost: more code (a delete step), and briefly two snapshots on disk during a rerun.

### Option b: date and time id, no delete step
How pulling the data would work:
1. The `snapshot_id` is the UTC **start date and time** of the run, so every run writes
   into its own new folder.
2. The run downloads and saves every active ticker, exactly as today.
3. The manifest is set to `COMPLETE` or `INCOMPLETE`.
4. Nothing is deleted. Several snapshots per day may exist. The transform step reads the
   most recent snapshot whose manifest is `COMPLETE`.
5. The future house-cleaning process (decision 13 in AGENTS.md) removes the extra snapshots.

- Benefit: simplest and safest; no snapshot is ever overwritten or deleted by the extraction.
- Cost: more disk space (about 116 MB per extra snapshot) until house-cleaning runs.
  This was the reason it was not chosen.

---

## E2. Corrupted file for one ticker during the transform

### Current behaviour (decided)
- If a **file-level check** fails for any ticker (file unreadable, row count different from
  the manifest, required column missing; checks F02 to F04 in `config/quality_rules.yaml`),
  the **whole transform run stops**. Curated is not rebuilt.

### Possible evolution (owner's instruction, not implemented)
How the transform would work:
1. A ticker whose new file fails a file-level check is **skipped**; the run continues with
   the other tickers.
2. For the skipped ticker, curated **keeps the most recent data available** for it (the
   version built from the last snapshot where its file passed every file-level check).
3. The run reports which tickers were carried over and from which snapshot.

- Benefit: one corrupted file does not block the whole universe.
- Costs and risks to discuss before implementing:
  - Curated would mix snapshots: the carried-over ticker lacks the newest sessions and its
    `adj_close` misses any newer dividend adjustment.
  - It relaxes decision 9 (only COMPLETE data is used) at ticker level, so curated must
    record, per ticker, which `snapshot_id` its data comes from.
  - Indicators and dashboards would need to show that the ticker's data is older
    (freshness badge per ticker, not per run).

---

## E3. "Reliable from" date per ticker

### Current behaviour (decided)
- Irregular source data is kept as delivered (decision 32 in AGENTS.md). Indicators are
  calculated over the whole history, including early years with frozen or thinly traded prices.

### Possible evolution (not implemented)
1. Each ticker gets a date from which its data is considered reliable (known cases on
   snapshot `20261210`: HUBB 1994-10-31, AIG 1985, AMCR 2019-06-11, FERG 2021-03-08,
   SW 2024-07-08).
2. Charts, signals and any backtest ignore the data before that date.

- **Partly decided on 26 Dec 2026** (decision 69 in AGENTS.md): charts mark these periods, from a file
  edited by the owner, and hide nothing. Ignoring the data in signals or backtests stays open.
- Benefit: no meaningless signals in the early history of these tickers.
- To discuss before implementing: where the date lives (for example a column in
  `config/universe.csv`), who sets it, and whether indicators start at that date or are only
  hidden before it.

---

## E4. App that pulls the data (intended by the owner)

### Current behaviour (decided)
- Charts and dashboards are standalone HTML files in `reports/`. No Python runs once they are
  open, so custom settings can only be calculated when the chart is generated.

### Intended evolution (form not decided, not implemented)
1. An app, in whatever form, reads the data and shows charts and indicators.
2. The user can change the ticker, the date range and the indicator settings interactively.

- **Fixed condition:** the basis of the calculations does not change (decision 40 in
  AGENTS.md). The app uses the same indicator functions, always on the full history, and the
  date range only filters what is shown.
- **Streamlit was considered on 26 Dec 2026** and left for later. It builds the app (page, controls),
  and still needs a library to draw candlesticks, for example Plotly, so the charts could be reused.
  A dry run found no conflict with the pinned packages. It sends usage statistics by default, to be
  switched off. The viewer would need Python and the data, unlike an HTML file.
- To discuss before implementing: the form of the app, and whether it runs only on the local
  machine.

---

## E5. Watchlist dashboard and indicator states

### Current behaviour (decided)
- The published page has a header with facts only (decision 71 in AGENTS.md). No labels such as
  "uptrend" or "above SMA 200" are stored or shown (decision 42).

### Possible evolution (not implemented)
1. A table with one row per company: last price, % change, data date and indicator states.
2. Each state follows a written rule.

- Benefit: compares many companies at a glance.
- To discuss before implementing: the rule of each state; RSI, Stochastic, CCI and %B count as one
  signal (decisions 43 and 44); OBV and A/D levels are never compared across tickers (decision 36).

---

## E6. Public demo page with made-up prices

### Current behaviour
- The public repository holds `reports/technical_indicators.html` (the full price history of eight real
  companies) and three pictures of it (decisions 61 and 92 in AGENTS.md).
- **Problem found on 27 Dec 2026** (decision 93): Yahoo's terms do not allow its data to be reproduced
  or redistributed without written permission.

### Possible evolution (planned at the owner's request, not approved, not implemented)
A demo page with **made-up prices** becomes the public one. The page with real prices stays on the
owner's machine. Visitors can use every feature, and the repository no longer shares Yahoo's data.

**Rules of the demo**
1. The same code calculates and draws: only the prices are made up, never the indicators.
2. The prices are generated from scratch, with a fixed starting number, so every run gives the same
   page. They are **not** a changed copy of real prices, which could still count as Yahoo's data.
3. Nobody can mistake it for real data: invented names and tickers, a visible "Made-up prices" line in the
   header, and the same words in every picture.
4. Made-up data never enters `data/raw/`, `data/curated/` or `data/marts/`.

**Proposed companies, each one showing something different**

| Invented company | What it shows |
|---|---|
| Steady growth | Averages and total return, with regular small dividends |
| Large swings | RSI, MACD, Bollinger Bands, volatility, broken support |
| Special dividend | One dividend above 5% of the price, so its amount is written on the chart (decision 72). None of the eight real companies has one |
| Data problems | An unreliable period, a false price drop and a wrong volume. The real page shows no false drop |

**Steps, one owner "go" each**
1. **Prices:** a new module generates daily open, high, low, close, adjusted close, volume and dividends on
   NYSE trading days, over about 12 years. Every row must pass the existing quality checks.
2. **Indicators:** the made-up prices are written as a small curated layer in `data/demo/` (never committed),
   and the existing indicator build runs on it. Its functions already accept other folders.
3. **Page:** `reports/technical_indicators_demo.html`, from the existing template. To change: the source text,
   the "Made-up prices" line, the note about how the companies were chosen, and a separate list of data
   problems.
4. **Real page kept local:** it is written to a folder that Git ignores, so it cannot be committed by mistake.
5. **README:** new pictures and texts from the demo page.
6. **Clean the Git history** (below), then make the repository public again.

**Cleaning the Git history** (rewrites GitHub's history and is hard to undo: needs its own approval)
- Deleting the files is not enough. Commits `0d275e7`, `2be9a45` and `f4408e6` contain real prices, and so
  does every later commit until the files are removed.
- Before: repository private, and a complete backup copy outside the project folder.
- **Option a (recommended): a new GitHub repository** that receives only the cleaned history; the old one
  is deleted by the owner. Nothing of the old commits remains there. Cost: a new start for stars, forks and issues.
- **Option b: rewrite the history of the same repository.** Same address, but GitHub can keep old commits
  reachable by their id until it removes them, which may need a request to its support.
- After: search every commit for the page, the pictures and real prices, before going public.
- Copies already downloaded by others cannot be recalled.

- Benefit: all the work can be seen and used, and GitHub Pages becomes possible, because the demo has no
  redistribution problem.
- Costs: made-up prices are less attractive than Apple or Nvidia; made-up series look simpler than real ones;
  one more module to maintain.
- **Does not solve:** Yahoo's terms also require permission for automated collection, so they concern
  the yfinance download itself, even for private use.
- Alternatives: written permission from Yahoo; a data source that allows redistribution (changes decision 2).
- To decide before implementing: number and names of the companies; option a or b; whether
  `config/universe.csv` can stay public (it holds index members and GICS sectors, whose terms were not
  checked); whether to use GitHub Pages.
