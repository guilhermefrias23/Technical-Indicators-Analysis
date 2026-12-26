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
