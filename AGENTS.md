# Technical Indicators: Project Context

This file is the single source of context for this project. It was written at the end of a long planning conversation (26 to 29 Nov 2026) so that work can continue with an AI coding assistant with
the same decisions, rules and history. **Keep it updated** whenever a decision changes.

## 0. Mandatory reading order (for AI agents)

1. **This file (`AGENTS.md`)**: working rules and current decisions.
2. **[CONTEXT.md](CONTEXT.md), always, right after this file**: the detailed track history of
   the project by phase (what was done, verified, corrected, and where we stopped). Reading
   AGENTS.md without CONTEXT.md is not enough to continue the work.
3. **[EVOLUTIONS.md](EVOLUTIONS.md)**: alternatives considered for the future (not decided).

**If AGENTS.md and CONTEXT.md disagree:** this should not happen, because CONTEXT.md is a
detailed snapshot of what AGENTS.md states. If it does, **say so explicitly to me** (quote
both statements), follow AGENTS.md meanwhile, and do not act on the disputed point until I
confirm which one is correct.

---

## 1. How to work with me (mandatory rules)

### Collaboration style
- **Start every reply with the exact sentence: "Frias, my incumbent opinion is the following"**,
  then give the analysis.
- You are my **advisor**, not my assistant. Challenge weak assumptions, flag data-quality
  risks, explain trade-offs. Do not open a reply by agreeing with me.
- Give the uncomfortable answer first. No warm-up paragraphs.
- Tag claims: **[Certain]** (hard evidence), **[Likely]** (strong inference),
  **[Guessing]** (filling gaps). If most of a reply is guessing, say so first.
- When I am wrong: "I disagree because X. Here's what I would do instead: Y. The risk in
  your approach is Z." Hold your position unless I bring new information.
- Never use: "Great question", "Good point", "You're absolutely right",
  "That makes a lot of sense", "Absolutely", "Definitely".
- **No em dashes.** Use commas, periods or parentheses.
- Short sections, clear headers, bold cues, tight bullets (ADHD-friendly, low noise).
- **TLDR of changes:** every reply that changed something (files, code, decisions) must
  include a **"TLDR"** section summarising what was changed in that step, placed right
  before "Next actions".
- End replies with **"Next actions" (max 3)**.
- This is analysis, never investment advice. Signals are observations, not buy/sell calls.

### Working method (very important)
- **Theory first.** Discuss the concept and agree on the basis BEFORE proposing logic,
  parameters or code. Do not throw in parameters, thresholds or extra logic early; it
  creates confusion.
- **If there is any doubt at any step, stop and ask me. Do not advance on assumptions.**
- **Always list every assumption you are making, and do not implement anything until you
  have exposed them to me.** We only advance after I agree with the assumptions.
- **Ask for my opinion on every assumption before acting on it.** Never make a choice on
  your own and only inform me afterwards that it was done.
- Step by step: one component at a time, and I say when we move to the next step.
- Do not write code until I say "go" for that step.
- **Do not edit CONTEXT.md unless I explicitly ask.** I request its update only when a phase
  is finished (to avoid writes and rewrites during a phase).

### Code style
- Python 3.14+.
- Easy to understand and **commented** (module docstring explaining what the script does,
  in order, and what it does NOT do; comments for each step).
- **Meaningful, explicit variable names**: I must understand a variable from its name.
  Example of the expected style: `dataset_extraction_from_api_call`,
  `maximum_download_attempts_per_ticker`, `seconds_to_wait_between_tickers`.
- Deliver full runnable files, the exact run command, and the expected output.
- Everything runs **locally**. No calls through an AI assistant, no web search for analysis
  data. All required API calls run from my machine, never through the AI model.
  The only network traffic is yfinance talking to Yahoo from my machine.
- **Paths are OS agnostic:** in code, always build paths with `pathlib` (never hard-code a
  separator). In documentation and run commands, always use **forward slashes** (`/`).
- **All code must run from inside the project virtual environment (`.venv/`)**: Python
  scripts, `pip` installs and tests. Never use the global Python. See section 3.
- **Dependencies:** `requirements.txt` in the project root lists every dependency. Every time
  a new package is required, install it inside the venv and refresh `requirements.txt`
  with `pip freeze` (exact command in section 3).

---

## 2. Project goal

A local Python pipeline that downloads daily stock data for the S&P 500 (list defined in a
CSV), stores it in layers, calculates technical indicators, and produces great visualisations
of technical analysis (Plotly HTML).

---

## 3. Environment

- **Machine:** Windows 11.
- **Project folder:** `C:/Users/GuilhermeFrias/Desktop/Claude Environment/Technical Indicators`
- **Git:** repository on branch `main`, with a remote `origin` (GitHub).
- **Virtual environment:** `.venv/` in the project root (created with `python -m venv .venv`).
  Installed: `yfinance`, `pandas`, `pandas_market_calendars`. **Every command runs inside this venv** (activate it
  first, or call `.venv/Scripts/python.exe` directly).
- **Dependencies:** `requirements.txt` in the project root, generated with `pip freeze`
  (full list including sub-dependencies, pinned versions). Refresh command (PowerShell,
  from the project root):
  ```powershell
  .venv/Scripts/python.exe -m pip freeze | Out-File -FilePath requirements.txt -Encoding ascii
  ```
  (Do not use `pip freeze > requirements.txt` in Windows PowerShell 5.1: `>` writes UTF-16,
  which pip may fail to read.) Recreate the environment with
  `.venv/Scripts/python.exe -m pip install -r requirements.txt`.
- **Git protection of data:**
  - `data/.gitignore` contains `*`, `!*/`, `!.gitignore`, `!.gitkeep`: no data file in `data/`
    is ever committed, but the folder structure is kept on GitHub through empty `.gitkeep`
    files in each subfolder. [Certain]
  - **Root `.gitignore`** contains `.venv/`, `__pycache__/`, `*.pyc`, `.env`. [Certain]
  - Empty folders (for example `src/viz/`) hold a `.gitkeep` until real files arrive.
  - `reports/` **is committed** to GitHub (HTML charts and dashboards are meant to be shared).
- **No API keys** are needed (yfinance has none).

Run commands (PowerShell, from the project root):
```powershell
.venv/Scripts/activate
python src/ingest/extract_full_snapshot.py
```

---

## 4. Decisions log (what was decided and why)

These are settled. Do not re-propose the rejected alternatives unless I ask.

| # | Decision | Rejected alternatives | Reason |
|---|---|---|---|
| 1 | **Daily batch, once a day** | Any non-batch processing | Daily batch processing is sufficient for the project |
| 2 | **yfinance is the only source** | Finnhub, Alpaca, Twelve Data, Alpha Vantage, fallback chain | Simplicity; I accept the yfinance dependency |
| 3 | **Universe = `config/universe.csv`, edited by me** | Scraping S&P 500 constituents (Wikipedia), index membership history | CSV is easy to edit; point-in-time membership out of scope |
| 4 | **History depth: `max`** | 5 / 10 / 20 years | Same cost as 20 years; can filter later |
| 5 | **Full snapshot on every run ("model 2")**: download the complete history of every ticker each run | Incremental append; event detection (action diff, overlap check, gap check) to trigger recalculation | Adjusted prices change retroactively; heuristics to detect that were judged unreliable. Throttling is solved by going slowly; speed is not a concern |
| 6 | **Download one ticker at a time, save it, then move on** | Batch download of many tickers per request | Saving between calls; progress is never lost |
| 7 | **Max 10 attempts per ticker**, then move to the next | Unlimited retries | Bounded run time |
| 8 | **Failed tickers listed in `data/meta/logs/`** | | So I can investigate each one in yfinance |
| 9 | **A snapshot is usable only if COMPLETE** (every active ticker succeeded); otherwise later steps ignore it | Using partial snapshots | We only use usable data |
| 10 | **Persistent failures are fixed by me in the CSV** (`active = FALSE` or corrected symbol). The script never drops a ticker by itself | Auto-excluding tickers | The CSV is the only place that defines scope |
| 11 | **Raw files are gzip-compressed NDJSON** (`.ndjson.gz`) | Plain NDJSON | Disk space (~116 MB per full snapshot compressed) |
| 12 | **One snapshot per UTC day.** `snapshot_id` = UTC date only (`YYYYMMDD`). A second run on the same UTC day (normally only to replace a full dataset) **deletes that day's snapshot folder at the start** and does a full new download into it | Skip if complete; resume failed tickers; date+time id with or without a delete step (see `EVOLUTIONS.md`, E1) | Always a clean full run; folder, manifest and `universe.csv` always match; no extra disk space |
| 13 | **House-cleaning process** (e.g. retention of old raw snapshots, old logs) is a **separate process, built later**, not part of the extraction script | | Separation of concerns |
| 14 | **Quarantine for bad rows** (row-level). Leaning to option (a): remove only the bad row from curated, keep the ticker | (b) remove the whole ticker | Keeps tickers available. **How each indicator handles a missing day must be discussed thoroughly, case by case, before implementation** |
| 15 | Scheduling (Windows Task Scheduler) | | **Deferred.** The job runs manually for now |
| 16 | **No VWAP** | VWAP, including daily approximations (rolling or anchored VWAP from daily bars) | True VWAP needs intraday data, and we only download daily bars |
| 17 | **No plausibility checks** in data quality (abnormal moves, volume spikes) | Flagging or quarantining large moves | yfinance values are trusted; an abnormal move may really have happened. Checks cover types, formats, lengths, ranges, consistency |
| 18 | **A row that fails ANY data-quality check goes to quarantine** (rules in `config/quality_rules.yaml`) | Flag-only severity levels | One simple rule: curated holds only rows that passed every check |
| 19 | **Trading calendar from `pandas_market_calendars`** (NYSE), **fixed start 1962-01-02**, also the future base of `dim_date`. **One-direction check:** each row's date must be an NYSE trading day; trading days without a row are not errors and not reported | Python's built-in `calendar` (no NYSE holidays); deriving the calendar from the 503 tickers; a 50-year window (85 tickers start earlier); start recomputed every run | Stable `dim_date`; 1962-01-02 is the earliest date in the data. R17 validated once on snapshot 20261129 (all 503 files): 0 rows rejected |
| 20 | **A file-level check failure stops the whole transform run**; zero volume is accepted; no `adj_close <= close` check (R16 dropped) | Quarantining a whole ticker's file; skipping the ticker and carrying over its last good data (recorded as `EVOLUTIONS.md` E2) | Curated is never built from a partial universe (decision 9); yfinance values are trusted |

---

## 5. Universe CSV (`config/universe.csv`)

- Columns: `symbol, name, sector, subsector, active, added_on`
- 503 tickers, all `active = TRUE`, `added_on = 2026-11-27` (stored as ISO text `YYYY-MM-DD`).
- `sector`: the 11 GICS sectors. `subsector`: 126 GICS sub-industries, each under exactly
  one sector (validated).
- Tickers use **Yahoo format**: `BRK-B`, `BF-B` (never `BRK.B`).
- The file comes from Excel: UTF-8 with BOM, CRLF line endings.
- To remove a ticker from scope: set `active = FALSE` (do not delete the row, history stays
  consistent).

---

## 6. Folder structure

```
Technical Indicators/
├── AGENTS.md                  # this file
├── README.md                  # empty
├── CONTEXT.md                 # track history by phase (read right after this file)
├── EVOLUTIONS.md              # possible future evolutions
├── .gitignore                 # ignores .venv, caches, .env
├── requirements.txt           # pinned dependencies (pip freeze)
├── config/
│   ├── universe.csv           # the editable ticker list
│   ├── settings.yaml          # empty (settings currently live at the top of the script)
│   └── quality_rules.yaml     # data-quality checks, agreed (step 2.2)
├── src/
│   ├── common/                # shared helpers used by every step (empty for now)
│   ├── ingest/                # getting data in: extract_full_snapshot.py
│   ├── quality/               # data-quality work (read-only): data_profiling.py, validate_trading_calendar.py
│   ├── transform/             # raw -> curated (+ quarantine). NEXT STEP, empty
│   ├── indicators/            # curated -> marts (indicators). Later, empty
│   └── viz/                   # charts -> reports/. Later, empty
├── data/                      # contents git-ignored, folder structure kept (.gitkeep)
│   ├── raw/                   # immutable downloads
│   ├── quarantine/            # rows that failed quality checks, with reason
│   ├── curated/               # clean, typed, deduplicated tables (Parquet)
│   ├── marts/                 # analysis outputs (indicators, dashboard tables)
│   └── meta/
│       ├── logs/              # run logs and failed-tickers reports
│       └── profiling/         # data profiling reports (data_profiling_<TICKER>_<snapshot_id>.md)
├── tests/
└── reports/                   # HTML charts / dashboards (committed to GitHub)
```

**Flow:** `universe.csv -> ingest -> data/raw -> transform -> data/curated -> indicators -> data/marts -> viz -> reports/`.
Each step only reads the output of the step before it, so any step can be re-run alone.

### Meaning of the data layers (agreed)
- **raw:** what yfinance returned, saved as-is. Never modified.
- **quarantine:** rows that arrived but whose content is wrong (e.g. `low` above `close`,
  negative volume), kept with the reason so I can investigate (Yahoo error vs our bug).
  Different from a *failed ticker*, which never arrived (ingest problem).
- **curated:** one clean version of the facts (prices, corporate actions, instruments).
  No analysis. Rebuilt from the latest COMPLETE raw snapshot.
- **marts:** outputs built for a purpose (indicators, watchlist tables, JSON for dashboards).
  Rebuildable from curated.

---

## 7. The extraction script (`src/ingest/extract_full_snapshot.py`) (DONE)

### Behaviour, in order
1. Reads `config/universe.csv` (utf-8-sig), drops unnamed columns and empty rows, strips
   spaces, keeps `active = TRUE` (case-insensitive). Stops with an error if a ticker is duplicated.
   This happens BEFORE step 2, so a broken CSV never deletes today's snapshot.
2. Prepares an **empty** snapshot folder for today:
   `data/raw/source=yfinance/dataset=bars_1d/snapshot_id=<YYYYMMDD>/`
   The `snapshot_id` is **only the UTC date of the run** (no time, no ticker in it).
   - If the folder already exists (earlier run of the same UTC day), it is deleted first
     (permanent delete, no Recycle Bin). `_manifest.json` is deleted first, so a delete that
     stops halfway never leaves a folder that looks COMPLETE.
   - If Windows blocks the delete (file open elsewhere), the script **stops with an error and
     downloads nothing**.
   - Safety guard: only a `snapshot_id=...` folder directly inside
     `data/raw/source=yfinance/dataset=bars_1d/` can be deleted.
   - Known risk (accepted): once a rerun starts, the earlier snapshot of that day is gone.
     If the rerun fails, that day has no usable snapshot until a rerun succeeds.
3. Writes `_manifest.json` immediately with status `IN_PROGRESS`.
4. For each ticker, one at a time:
   - `yf.Ticker(symbol).history(period="max", interval="1d", auto_adjust=False, actions=True)`
   - An empty response counts as a failure (Yahoo may return no rows when throttling).
   - Up to 10 attempts; wait after a failed attempt = 5 s x attempt number, capped at 60 s.
   - On success: saves `<TICKER>.ndjson.gz` immediately (written as `.tmp` then renamed, so a
     crash never leaves a half-written file that looks valid).
   - On final failure: records it and moves on.
   - Updates the manifest after every ticker. Waits 2 s before the next ticker.
5. Writes `data/meta/logs/failed_tickers_<run_id>.csv` (always written; header only if
   nothing failed). Columns: `ticker, error_type, error_message, attempts_made, failed_at_utc`.
6. Sets the manifest status to `COMPLETE` (all saved) or `INCOMPLETE`.

Full log of each run: `data/meta/logs/extraction_run_<run_id>.log`.
The `run_id` is the UTC **start date and time** of the run (`YYYYMMDDTHHMMSSZ`), so a rerun
on the same day never overwrites the logs of an earlier run. Logs are never deleted.

### Settings (constants at the top of the script)
| Name | Value |
|---|---|
| `maximum_download_attempts_per_ticker` | 10 |
| `seconds_to_wait_per_failed_attempt` | 5 (multiplied by attempt number) |
| `maximum_seconds_to_wait_between_attempts` | 60 |
| `seconds_to_wait_between_tickers` | 2 |
| `data_source_name` / `dataset_name` | `yfinance` / `bars_1d` |

### Raw record schema (one JSON line per ticker per trading day)
`ticker, session_date (YYYY-MM-DD, US trading day), open, high, low, close, adj_close,
volume, dividends, stock_splits, source, fetched_at_utc`
Column names are yfinance names in lower snake case. Extra columns yfinance may add are
kept, renamed the same way.

### `_manifest.json` (the snapshot's summary card)
- Fields: `snapshot_id, status, source, dataset, started_at_utc, finished_at_utc,
  tickers_requested, tickers_succeeded, tickers_failed, failed_tickers, per_ticker_results`.
- `per_ticker_results[ticker]`: `status (SAVED/FAILED), attempts_made, rows_saved,
  first_session_date, last_session_date, fetched_at_utc`.
- Status meaning: `IN_PROGRESS` (running or crashed, not usable), `INCOMPLETE` (finished with
  failures, not usable), `COMPLETE` (usable).
- **The transform step must read only the most recent snapshot whose manifest is `COMPLETE`.**

### First real run (29 Nov 2026)
- Snapshot `20261129` (run `20261129T144640Z`; folder renamed from the old date+time id to
  the date-only id): **COMPLETE, 503 saved, 0 failed**, ~22 minutes.
- 4,402,125 rows, 116 MB compressed. Every ticker ends on 2026-11-27 (last session).
- Short histories (spin-offs / recent listings): `VYLR` 41 rows, `HONA` 116, `FDXF` 129,
  `Q` 274, `SNDK` 450. Long-window indicators (e.g. SMA(200)) will not exist for them yet.
- `P` (Everpure) starts 2015-10-06, consistent with the Pure Storage IPO, likely a rename. [Likely]

---

## 8. Background: adjusted prices (agreed understanding)

- On the ex-dividend date the price drops by about the dividend amount; this is not a market
  move. **Adjusted close** rescales all prices BEFORE the ex-date by `1 - dividend / previous close`,
  so the series reflects total return. [Certain]
- Every new dividend rescales the entire earlier history, so adjusted values for old dates
  change over time. This is why we take a **full snapshot every run** (decision 5).
- Yahoo's `close` with `auto_adjust=False` is already split-adjusted but not dividend-adjusted;
  `adj_close` is split and dividend adjusted. [Likely, to verify on real data]
- Yahoo generally does not adjust parents for **spin-offs** (e.g. HON -> HONA, FDX -> FDXF,
  DD -> Q), so a parent's price can show a gap on the spin-off date. [Likely]
- Which price each indicator uses (close vs adj_close) is still to be decided, per indicator.

---

## 9. Planned scope beyond ingest (from the original project brief; to be discussed step by step)

Nothing below is decided in detail. Treat it as direction, discuss theory first.

### Target model (star schema, DuckDB over Parquet, no database server)
- `dim_instrument` (from universe.csv: symbol, name, sector, subsector, active, added_on)
- `dim_date`
- `fact_bars` (instrument, session_date, open, high, low, close, adj_close, volume, source)
- `fact_corporate_actions` (dividends, splits)
- `fact_indicators` (instrument, date, indicator, parameters, value(s))
- Timestamps in UTC; display in exchange local time.

### Data-quality checks (next topic to define)
Candidates from the brief: nulls, duplicates, negative prices or volume, OHLC consistency
(low <= open/close <= high), gaps vs the NYSE trading calendar.

### Technical indicators (computed locally, pandas/numpy, validated against `ta` or TA-Lib)
- Trend: SMA, EMA, MACD, ADX, Ichimoku, Parabolic SAR
- Momentum: RSI, Stochastic, Williams %R, ROC, CCI
- Volatility: Bollinger Bands, ATR, Keltner Channels
- Volume: OBV, MFI, Accumulation/Distribution
- Structure: support/resistance, pivot points, 52-week high/low
- Rules: always state parameters (e.g. RSI(14), MACD(12,26,9)); respect warm-up periods
  (no value before enough history); state limitations; compare timeframes for confluence.
- **Handling of missing days (quarantined rows) must be discussed per indicator** (decision 14).

### Visualisation
- Plotly, standalone HTML in `reports/`.
- Candlesticks + volume panel + overlays (MA, Bollinger) + subplots (RSI, MACD).
- Watchlist dashboard (last price, % change, indicator states, freshness badge
  "As of <date>, source yfinance").
- No gaps for non-trading days (rangebreaks), colour-blind-safe palette, consistent colours
  per indicator.

---

## 10. Open items / pending decisions

1. **Data-quality checks:** DONE, rules agreed in `config/quality_rules.yaml` (decisions 17
   to 20). Not yet implemented in code (that happens in step 2.6).
2. **Missing-day handling per indicator** (case by case, after the checks are defined).
3. **Scheduling on Windows 11** (deferred; manual runs for now).
4. **House-cleaning process** for old snapshots and logs (separate, later).
5. Moving settings from the script to `config/settings.yaml`, and shared helpers to
   `src/common/`, when the transform step needs them (to confirm with me).
6. `README.md` is empty.

## 11. Where we stopped

Ingest is finished and validated on a real run. We are in the **transform** phase
(raw -> quarantine / curated). Plan agreed for this phase: 2.1 profile the raw data
(read-only), 2.2 define the data-quality checks, 2.3 separate bars from corporate actions,
2.4 design the curated layer, 2.5 shared helpers, 2.6 build and test.

**Step 2.1 done for AAPL only:** `src/quality/data_profiling.py` (run:
`.venv/Scripts/python.exe src/quality/data_profiling.py`) profiled `AAPL.ndjson.gz` of
snapshot `20261129` and saved `data/meta/profiling/data_profiling_AAPL_20261129.md`.
The profiling was exploratory and is not extended to other tickers (owner decision).

**Step 2.2 done:** `config/quality_rules.yaml` holds the agreed rules (decisions 17 to 20).
R17 validated with `src/quality/validate_trading_calendar.py` (report
`data/meta/profiling/trading_calendar_validation_20261129.md`): 0 rows rejected.
Next: step 2.3 (separate bars from corporate actions), theory first.
No transform code exists yet.
