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

### Git
- **No AI attribution** in commit messages or pull request texts: no `Co-Authored-By` line, no
  "Generated with" line, no session link. I am the only author shown on GitHub.
- Work directly on `main`: no branches.
- Commit or push only when I ask.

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
  Installed: `yfinance`, `pandas`, `pandas_market_calendars`, `pyyaml`, `pyarrow`, `pytest`, `TA-Lib` (calculations and tests, decision 47), `plotly` (charts). **Every command runs inside this venv** (activate it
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

Run commands (PowerShell, from the project root). Scripts run **as modules** (`-m`, dotted
path, no `.py`) so they can import the shared helpers in `src/common/` (decision 23):
```powershell
.venv/Scripts/python.exe -m src.ingest.extract_full_snapshot
.venv/Scripts/python.exe -m src.quality.data_profiling
.venv/Scripts/python.exe -m src.quality.validate_trading_calendar
.venv/Scripts/python.exe -m src.transform.build_curated
.venv/Scripts/python.exe -m src.indicators.build_marts
.venv/Scripts/python.exe -m src.viz.build_chart_page
.venv/Scripts/python.exe -m pytest tests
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
| 14 | **Quarantine for bad rows** (row-level). Leaning to option (a): remove only the bad row from curated, keep the ticker | (b) remove the whole ticker | Keeps tickers available. **How each indicator handles a missing day must be discussed thoroughly, case by case, before implementation** (done: decisions 30 to 37) |
| 15 | Scheduling (Windows Task Scheduler) | | **Deferred.** The job runs manually for now |
| 16 | **No VWAP** | VWAP, including daily approximations (rolling or anchored VWAP from daily bars) | True VWAP needs intraday data, and we only download daily bars |
| 17 | **No plausibility checks** in data quality (abnormal moves, volume spikes) | Flagging or quarantining large moves | yfinance values are trusted; an abnormal move may really have happened. Checks cover types, formats, lengths, ranges, consistency |
| 18 | **A row that fails ANY data-quality check goes to quarantine** (rules in `config/quality_rules.yaml`) | Flag-only severity levels | One simple rule: curated holds only rows that passed every check |
| 19 | **Trading calendar from `pandas_market_calendars`** (NYSE), **fixed start 1962-01-02**, also the future base of `dim_date`. **One-direction check:** each row's date must be an NYSE trading day; trading days without a row are not errors and not reported | Python's built-in `calendar` (no NYSE holidays); deriving the calendar from the 503 tickers; a 50-year window (85 tickers start earlier); start recomputed every run | Stable `dim_date`; 1962-01-02 is the earliest date in the data. R17 validated once on snapshot 20261129 (all 503 files): 0 rows rejected |
| 20 | **A file-level check failure stops the whole transform run**; zero volume is accepted; no `adj_close <= close` check (R16 dropped) | Quarantining a whole ticker's file; skipping the ticker and carrying over its last good data (recorded as `EVOLUTIONS.md` E2) | Curated is never built from a partial universe (decision 9); yfinance values are trusted |
| 21 | **Bars and corporate actions separated by column, after the checks.** The whole raw row is checked first; a failing row goes to quarantine with every raw column (its dividend/split stays visible there). A passing row feeds `fact_bars` (no `dividends`/`stock_splits`) and `fact_corporate_actions` (long format, one row per non-zero value: `ticker, ex_date, action_type (dividend \| split), value, snapshot_id`). Date = ex-date; dividends stored as-is (split-adjusted units); split value = ratio | Separating before the checks; two separate tables for dividends and splits | No price-less action rows exist (AAPL profiling); `adj_close` already carries the dividend adjustment, so the actions table is informational |
| 22 | **Curated layer design:** one Parquet file per table in `data/curated/` (`fact_bars`, `fact_corporate_actions`, `dim_instrument`, `dim_date`), **overwritten on every run** (written as `.tmp`, then renamed). `dim_instrument` = every row of `universe.csv` (inactive included); `dim_date` = NYSE calendar from 1962-01-02 to the last session of the snapshot. **Quarantine:** `data/quarantine/quarantined_rows.csv`, overwritten every run (raw row + `snapshot_id, failed_check_ids, failure_reasons, quarantined_at_utc`). New dependencies approved, to install at build time: `pyarrow`, `pyyaml`, `duckdb`, `pytest` | One file per ticker; one curated version kept per snapshot; quarantine as Parquet or kept per snapshot | Cross-ticker reads stay simple and fast (~4.4M rows is small); any older curated can be rebuilt from its raw snapshot; few quarantined rows expected and CSV is easy to read when debugging |
| 23 | **Shared code and settings (step 2.5).** Shared helpers live in `src/common/` (`paths`, `settings`, `snapshots`, `universe`, `trading_calendar`, `files`, `run_logging`, `markdown_tables`); every value lives once in `config/settings.yaml` (source, ingest, calendar, curated and quarantine file names, profiling). The calendar start is defined only in `settings.yaml`; `quality_rules.yaml` points to it. Scripts run as modules: `.venv/Scripts/python.exe -m src.<folder>.<script>` from the project root. Ingest refactored to use them, behaviour unchanged | Copies of helpers in each script; installable package (`pip install -e .` writes a machine-specific path into `requirements.txt`); `sys.path` lines in each script | One version of each rule (e.g. which snapshot is usable) for every step; no drift between scripts |
| 24 | **Stale-ticker check in ingest** (informational): a SAVED ticker whose `last_session_date` is older than the most recent `last_session_date` of all SAVED tickers **in the same snapshot** is flagged `STALE` in the manifest and logged as a warning; its file is kept and the snapshot can still be COMPLETE. The owner then checks it and sets `active = FALSE` if delisted. An empty yfinance response stays a FAILURE (after 10 attempts) | A zero-rows check (TECH and AES returned 1 row each, so it would not catch them); comparing with previous snapshots; empty response as a non-failure status (indistinguishable from throttling) | Catches delistings with no thresholds and no history (proved on snapshot 20261210: flags exactly AES and TECH) |
| 25 | **`added_on` in `universe.csv` may be `YYYY-MM-DD` or `DD/MM/YYYY`** (Excel rewrites it); the code building `dim_instrument` accepts both | Forcing the owner to keep ISO text | Excel re-saves dates in the local format |
| 26 | **Transform implementation (step 2.6):** checks in `src/quality/quality_checks.py`, run in `src/transform/build_curated.py`. The run stops if the check ids of `quality_rules.yaml` differ from the code, on any file-level failure, or if rows read != `fact_bars` + quarantined. Nothing is written before all checks and the reconciliation pass; outputs go to `.tmp`, then are all renamed, `data/curated/_curated_manifest.json` last (snapshot_id, run_id, rows per table, failures per check). `dim_date` = trading days only (`session_date, year, quarter, month, day, weekday, iso_week`). Types: prices float64 as read, volume int64, dates as Parquet dates, `active` boolean. `quarantined_rows.csv` always written (header only if empty). A missing/null value fails R01 only and a wrong type R02 to R04 only; other checks evaluate only valid values. `duckdb` deferred until a step uses it | Check logic inside the transform script; writing files ticker by ticker | Testable checks; all-or-nothing outputs; one reason per bad value |
| 27 | **Price-less corporate-action rows stay in quarantine** (option A): a raw row with a dividend/split but no prices fails R01 and goes to quarantine whole; its action is NOT in `fact_corporate_actions` (only case today: HUBB 1977-08-08, 4:3 split) | (B) extracting actions from every row before the price checks; (C) an "action-only row" exception | Very minor (1 row in 4.39M); prices are unaffected (Yahoo's close/adj_close already carry the adjustment); the row stays visible in quarantine |
| 28 | **Indicator scope (phase 3).** Trend: SMA, EMA, MACD, ADX (with +DI/-DI, one indicator), Parabolic SAR, Ichimoku. Momentum: RSI, Stochastic, CCI, ROC. Volatility: Bollinger Bands, ATR, Keltner Channels, historical volatility. Volume: OBV, MFI, Accumulation/Distribution, Chaikin Money Flow. Structure: 52-week high/low, swing highs/lows, support/resistance (decision 37). Daily bars only, no weekly view for now. Relative strength and breadth are **deferred** | Implied volatility (needs option prices); Williams %R (equals raw Stochastic %K - 100); excluding the volume group (only VWAP needs intraday data, decision 16) | Avoids duplicate indicators and false confluence |
| 29 | **Price basis per indicator.** Dividend-adjusted prices for everything except structure: `adj_close` for close-only indicators; high and low multiplied by `adj_close / close` for indicators that use them (since decision 51, one factor per period between two dividends). Volume as delivered by Yahoo. Structure uses split-adjusted prices (`high`, `low`, `close` as stored). Candles and overlays share one **displayed** scale, the split-adjusted one (clarified by decision 56) | Unadjusted close everywhere | An ex-dividend drop is not a market move. Volume checked on AAPL's 5 splits (snapshot `20261210`): already split-adjusted |
| 30 | **Missing days in moving averages (SMA, EMA, and MACD, which is built from EMAs):** use the last N **available** days. No value is stored on the missing day itself. The indicator run reports missing days per ticker (information only, blocks nothing). Zero-volume rows stay in the averages | Averaging the N-1 days left; blank until the window is clean; repeating the previous close (invents a price) | Every value comes from a real price and the distortion is small. Snapshot `20261210`: 123 missing days in total (HUBB 122, LMT 1), only 1 since 2000 |
| 31 | **ADX, Parabolic SAR, Ichimoku:** missing days follow decision 30 (use the available days). On frozen prices, ADX is **blank** when the price did not move at all in the whole window; SAR and Ichimoku are calculated normally. Ichimoku values are stored on the day they are calculated (shifted only when drawing) and the lagging line is not stored | Calculating ADX on frozen prices; storing shifted Ichimoku lines | On a frozen price, ADX keeps showing its last trend. Storing shifted lines leaks future data into past dates |
| 32 | **Irregular source data is kept as delivered** (HUBB, AIG, AMCR, SW, FERG stay in the universe; decision 17 stands; no invented values). The indicator run reports frozen stretches per ticker, information only | Excluding the tickers; replacing or filling values | Tested on snapshot `20261210` (EMA 200; RSI, ATR, ADX 14): the last-day values with and without the bad period differ by at most 0.02% (SW), and by practically zero for the other four. Early history of these tickers is not reliable: HUBB before 1994-10-31, AIG before 1985, AMCR before 2019-06-11, SW before 2024-07-08, FERG before 2021-03-08 |
| 33 | **Momentum on frozen prices:** RSI, Stochastic and CCI are **blank** when the price did not move at all in the whole window | Calculating them anyway | RSI would keep showing its last value; Stochastic and CCI would divide by zero |
| 34 | **Momentum, other rules:** missing days follow decision 30 (RSI, Stochastic, CCI, ROC). ROC is calculated normally on frozen prices. "Frozen" is always tested on the **stored** `high`, `low`, `close`, never on adjusted prices (applies to ADX too). %D is blank if any %K it needs is blank. RSI of 0 or 100 is valid when prices moved in only one direction | Testing "frozen" on adjusted prices | Dividends move `adj_close` while the stored close is frozen (HUBB 1977 to 1994: 1 distinct close, 41 distinct `adj_close`) |
| 35 | **Volatility** (Bollinger, ATR, Keltner, historical volatility): missing days follow decision 30; calculated normally on frozen prices; %B is blank when the bands have no width. ATR **and MACD** are also stored as a % of price; Bollinger width is stored as a % of the middle band (changed by decision 44). Historical volatility uses daily log returns (annualised or not: decided with the parameters) | Storing only price-unit values | Zero volatility is the correct answer for a frozen price. Values in dollars cannot be compared across tickers and are rescaled by each new dividend; the % version is not |
| 36 | **Volume** (OBV, MFI, Accumulation/Distribution, Chaikin Money Flow): missing days follow decision 30. A/D and Chaikin count a day with high = low as neutral (zero). MFI is blank when the price is frozen for the whole window; Chaikin is blank when the whole window has no volume. OBV does not move on frozen days (tested on stored prices, decision 34). MFI of 0 or 100 is valid when money flowed in only one direction. OBV and A/D **levels** are never compared across tickers or used to rank them, only their direction | Ranking tickers by OBV or A/D level | OBV and A/D are running totals, so their level depends on where the data starts |
| 37 | **Structure:** 52-week high/low, swing highs/lows, support/resistance. The 52-week high/low uses the daily `high` and `low` over 52 **calendar** weeks including today (exception to decision 30) and is blank until the ticker has 52 weeks of history. Swings are stored with the peak date **and** the confirmation date, and used only from confirmation. Support = most recent confirmed swing low below the price; resistance = most recent confirmed swing high above it. Frozen stretches produce no swings | Classic pivot points (made for trading within the next day); grouping levels into zones for now (needs an invented tolerance) | A swing is only known some days later; storing it on the peak date alone would leak future data |
| 38 | **Spin-off volume stays as delivered** (known limit). Yahoo also rescales the parent's volume before a spin-off, although the share count did not change: older volume is too high for DD (2.39x), WDC (1.323x), FDX (1.241x) and about 5% too low for HON (0.9535, unless that value includes a real share change) | Correcting it with a hand-made list of which "splits" are real | MFI is not affected (price x volume cancels out); OBV and A/D weight the older period wrongly; Chaikin only while its window covers the date. Only these four cases were checked, older ones probably exist |
| 39 | **Warm-up:** fixed-window indicators are blank until the window is full. Indicators with memory (EMA, MACD, RSI, ATR, ADX, Keltner) are blank until the starting value weighs **less than 1%** (about 2.3 x N days for an EMA, 4.6 x N for RSI and ATR). Indicators built in stages (MACD signal line, ADX) wait for each stage in turn. Parabolic SAR starts once its two possible starts agree (corrected by decision 48), support/resistance after the first confirmed swing; OBV and A/D from the first day. Counted in available days (decision 30), except the 52-week high/low (decision 37) | Showing memory indicators as soon as the first N days are in | At that point the starting value still weighs about 13% (EMA) or 35% (RSI, ATR). The 1% is a convention |
| 40 | **Always calculate on the ticker's full history; the chart date range only filters what is shown.** One set of functions serves both uses: the standard indicators (agreed settings, all tickers) are stored in `data/marts/`; custom settings and values that depend on the chart's first date are calculated on the fly and never stored. Reports are standalone HTML for now; an app that pulls the data is **intended** for later (`EVOLUTIONS.md` E4) and must not change the basis of the calculations | Calculating only over the chart's date range | The same day would get different values depending on the zoom (AAPL 2026-07-13, ADX(14): 23.35 on full history, 34.80 from a 126-day window) |
| 41 | **Marts layout** (`data/marts/`, one Parquet file per table): `indicators_trend`, `indicators_momentum`, `indicators_volatility`, `indicators_volume`, `indicators_structure` (one row per ticker and day, **one column per indicator**, setting in the column name, e.g. `rsi_14`); `swing_points` (one row per swing: ticker, type, price, peak date, confirmation date); `dim_indicator` (one row per indicator column: name, settings, unit, price basis, warm-up); `indicator_data_report` (missing days and frozen stretches per ticker). Same safety rules as curated: rebuilt every run, written as `.tmp` then renamed, manifest last. Each daily table must have exactly the same rows as `fact_bars`, otherwise the run stops. Blanks have no stored reason for now | One row per value (`fact_indicators`, long format) | One row per value means about 88M rows for 20 columns instead of 4.4M, and must be rearranged before every chart; adding a column costs nothing because the tables are rebuilt every run |
| 42 | **Trend settings:** SMA 20, 50, 200; EMA 20, 50; MACD 12, 26, 9 (line, signal and histogram, each in price units and as a % of that day's `adj_close`); ADX, +DI, -DI 14; Parabolic SAR step 0.02, maximum 0.20; Ichimoku 9, 26, 52, drawn 26 days ahead (stored unshifted, decision 31). 19 columns. **Settings are never optimised on historical results.** Crossings and labels ("uptrend") are not stored in this phase | EMA 200 (largely repeats SMA 200, warm-up of 461 days); tuning settings on past data | Standard settings, the ones most people watch; tuning would mostly fit the past |
| 43 | **Momentum settings:** RSI 7 and 14; slow Stochastic 14, 3, 3 (%K and %D); CCI 20 (constant 0.015); ROC 21, 63, 252 days. 8 columns. RSI, Stochastic and CCI count as **one** signal in any later scoring. Levels such as 70/30 are not stored | RSI 21 (correlation 0.98 with RSI 14); ROC 12 (0.80 with RSI 14); fast Stochastic (noisy) | Median correlations per ticker, 491 tickers since 2010: RSI 14 with CCI 0.87, with Stochastic 0.84, with ROC 252 only 0.33 |
| 44 | **Volatility settings:** Bollinger 20 days, 2 standard deviations (divides by N), stored as upper, lower, width (% of the middle band) and %B; ATR 14 (price units and % of price); Keltner EMA 20 with 2 x ATR 10 (upper, lower); historical volatility 21 and 252 days (divides by N-1, annualised with 252 days). 10 columns; the middle lines are SMA 20 and EMA 20 in the trend table. %B belongs to the same single vote as RSI, Stochastic and CCI (decision 43) | Bollinger width as a % of price | The % of the middle band is the usual definition. %B has correlation 0.89 with RSI 14 |
| 45 | **Volume settings:** OBV and Accumulation/Distribution (no setting), MFI 14, Chaikin Money Flow 20, average volume 20 days. 5 columns | | Average volume added because no other indicator shows whether today's volume is unusual |
| 46 | **Structure settings:** a swing high (low) is a day whose stored `high` (`low`) is above (below) those of the **10 days before and the 10 days after**; it is confirmed 10 available days later. If equal highs or lows are close together, the first one counts. 6 columns: 52-week high, 52-week low, distance of the close to each in %, support, resistance. Support or resistance is blank when no level exists. All groups together: 48 columns, about 1.7 GB in `data/marts/` accepted (estimate) | 2, 3 or 5 days (many levels are noise); 20 days (about 8 levels a year, each known a month late) | Test on 100 tickers since 2010: 10 days gives about 16 swings a year, and the price has typically moved 5.7% by confirmation. A judgement about noise, not tuned on predictive results |
| 47 | **Build plan (phase 3), one step per owner "go":** 1 base, 2 trend, 3 momentum, 4 volatility, 5 volume, 6 structure, 7 close. One file per group in `src/indicators/` (calculation only, reusable by a future app); `src/indicators/build_marts.py` runs everything, writes one ticker at a time to the `.tmp` files, and stops if curated has no manifest or does not match it. Settings in `config/settings.yaml`. **Who calculates (changed 25 Dec 2026, before step 3):** TA-Lib calculates RSI, Stochastic, CCI, ROC, Bollinger, ATR, MFI, OBV and A/D; Keltner combines TA-Lib's ATR with our EMA; our own code calculates historical volatility, Chaikin, structure and the trend group (step 2, already built and equal to TA-Lib, not rewritten). Our rules (warm-up, blanks on frozen prices) are applied on top of TA-Lib's values. **Tests:** what TA-Lib calculates is compared with a short formula of ours or an example worked out by hand; the trend group is compared with TA-Lib; the rest uses examples worked out by hand. Until step 6 is done, `data/marts/` holds only the groups already built | `ta` (pip found no ready-made version for our setup); our own code for every indicator (first version of this decision); rewriting the trend group with TA-Lib; relying on knowledge alone as the check | Widely used and reviewed formulas are safer than new ones. A wrong formula, or a wrong call to TA-Lib, does not crash, it draws a believable line, so an independent check is still needed |
| 48 | **Trend implementation (build step 2).** (a) **Parabolic SAR:** its first direction is a guess, so both guesses (rising, falling) are followed and it is blank until they agree; from then on they are identical. (b) Averages with memory calculated by our code (trend group, Keltner's EMA) start from the first available value; those calculated by TA-Lib (RSI, ATR) start from its average of the first N changes, and the 1% rule (decision 39) is counted from there, so RSI 14 has 77 blank days instead of 64. (c) ADX starts on day 2 (it needs a previous day); ADX, +DI and -DI are blank when the last 14 available days are frozen, the calculation continues underneath, and they wait until the price has moved if it never did since the start. (d) Ichimoku uses adjusted highs and lows; each line appears when its own window is full. (e) `dim_indicator` columns: `column_name, indicator_name, indicator_group, settings, unit, price_basis, warm_up_in_days` (first available days without a value; blank for SAR, which varies by ticker), `warm_up_rule`. (f) For the trend group, TA-Lib is compared loosely on the first day shown and strictly once the start has no effect | SAR from its first reversal (old decision 39); starting averages from the mean of the first N days | In 201 of 501 tickers the SAR still depended on the guess after both versions had reversed (up to 97 days). The two ways to start an EMA differ by 0.04% (EMA 20) and 0.07% (EMA 50) on the first day shown (medians) |
| 49 | **Momentum implementation (build step 3).** TA-Lib calculates, our rules blank (decision 47). (a) RSI and ROC use `adj_close`; Stochastic and CCI use adjusted high, low and close. (b) Blank first days: RSI 7: 37, RSI 14: 77, both Stochastic lines: 17 (TA-Lib starts them together), CCI 20: 19, ROC: 21, 63, 252. (c) RSI and CCI are blank when their last N days are frozen. (d) %K averages 3 raw values and is blank if **any** of them comes from a frozen window; %D is blank if any %K it needs is blank. (e) CCI is also blank when the average price (high, low, close) is the same on all 20 days although each day has a range (zero divided by zero). (f) Stochastic is limited to 0 to 100 (computer rounding). (g) The CCI constant 0.015 is built into TA-Lib, so it is recorded in `dim_indicator` and not in `settings.yaml` | Keeping TA-Lib's values on frozen prices; showing CCI as 0 when it has no spread | On a frozen price TA-Lib returns RSI 50, Stochastic 0 and CCI 0, which look like real values. Case (e): 211 days in 7 tickers, all in 1990 or earlier |
| 50 | **Volatility implementation (build step 4).** TA-Lib calculates Bollinger and ATR; Keltner is our EMA 20 with TA-Lib's ATR 10; historical volatility is our own code (decision 47). (a) Bollinger and historical volatility use `adj_close`; ATR and Keltner also use adjusted high and low. (b) Blank first days: Bollinger 19, ATR 14: 77, Keltner 54, historical volatility 21 and 252. (c) %B is blank when the bands have no width **and also** when the stored price is frozen for the whole 20 days; everything else is calculated normally on frozen prices (decision 35). (d) Lower bands at or below zero are kept as calculated. (e) %B scale: 0 = lower band, 1 = upper band, can go outside. (f) Historical volatility is annualised, in %, and exactly 0 when the price did not change | Showing %B when only a dividend moved the adjusted price; cutting the lower bands at zero | A dividend inside a frozen stretch gives the bands a small width that no trade caused (922 days in 5 tickers, mostly HUBB). Lower band at or below zero: 164 Bollinger days in 14 tickers, 237 Keltner days in 2 tickers |
| 51 | **Yahoo's rounding must not decide a signal** (correction of steps 1 and 2). (a) One adjustment factor for all the days between two dividends: the median of `adj_close / close` in that period, with ex-dates from `fact_corporate_actions`; the adjusted close stays within 0.0002% of Yahoo's `adj_close`. (b) In ADX, if the upward and downward moves are equal apart from Yahoo's rounding, neither counts. The rounding limit is 0.0000025 in price units plus 0.00003% of the price (`largest_rounding_difference` in `price_basis.py`). (c) The run stops if `adj_close / close` is more than 0.001% away from its period's factor (probably a missing dividend) | `adj_close / close` of each day (first version) | Yahoo rounds `adj_close`, so the factor wobbled by about 0.0001% a day and decided every comparison between equal prices. Rounding differences reach 0.6 times the limit; the smallest real move between two days without a dividend is more than 5 times the limit. Comparing with TA-Lib did not show it, because both received the same prices |
| 52 | **Volume implementation (build step 5).** TA-Lib calculates OBV, A/D and MFI; Chaikin and average volume are our own code. (a) Adjusted prices (decision 51), volume as delivered. (b) OBV starts with the first day's volume and does not move on frozen days, even if a dividend moves the adjusted price. (c) MFI: a day whose average price is unchanged, apart from Yahoo's rounding, counts on neither side. (d) MFI is blank when the last 14 days are frozen (decision 36) **and also** when no money flowed in either direction in those days. (e) Chaikin is blank when the 20 days have no volume. (f) Blank first days: OBV and A/D none, MFI 14, Chaikin and average volume 19. (g) Units: shares for OBV, A/D and average volume; MFI 0 to 100; Chaikin -1 to 1 | Showing MFI as 0 when no money flowed (what TA-Lib does); letting rounding decide the side of an unchanged day (moved MFI by up to 100 points) | Zero divided by zero has no answer. MFI has 10,294 blank days after the first 14 (7,785 frozen, 2,509 without flow) in 28 tickers |
| 53 | **Structure implementation (build step 6).** Our own code, stored split-adjusted prices (decision 29). (a) 52 weeks = 364 calendar days including today; blank until the ticker's first bar is 364 days old; missing days inside the window are ignored. Distance = `close / level - 1`, in %. (b) A swing must be strictly beyond the 10 days before and at least equal to the 10 days after. (c) No swing if the price jumped and then did not move at all on the 10 days after (high = low = the swing price); if only the high (or low) repeats while the rest of the price moves, it is a real level. (d) `swing_points` holds confirmed swings only: `ticker, swing_type (high/low), price, peak_date, confirmation_date`. (e) Support and resistance use a swing from its confirmation day on, compared with that day's close; a level equal to the close does not count. (f) A level the price already closed through counts again when the price comes back; there is no age limit; a broken resistance does not become support. (g) `warm_up_in_days` is blank for the 6 columns (varies by ticker) | Nearest level instead of the most recent; dropping broken or old levels | Since 2020 the most recent level is also the nearest on only 20% (resistance) and 25% (support) of the days: with decades of history some old level is almost always close to the price, mostly by coincidence. Levels already closed through: about 10% of the days. **Known limits:** large special dividends leave old levels too high (6 dividends above 5% since 2020; GEN, February 2020, 42%); charts cannot show these levels and the dividend-adjusted averages on the same price scale over a long history without converting them (solved by decision 56) |
| 54 | **A refused file replacement is tried again**: up to 10 retries, 0.5 seconds apart, then the original error stops the run. One function (`replace_file` in `src/common/files.py`) for every output; numbers in `config/settings.yaml` (`file_writing`) | Stopping at the first refusal; waiting without a limit | Windows can refuse to replace a file that another program has open. On 25 Dec 2026 this stopped an extraction at ticker 208 of 501 (run `20261225T121411Z`) |
| 55 | **Yahoo's rounding must not decide OBV and Parabolic SAR either** (completes decision 51, same limit). OBV: a day whose adjusted close is unchanged apart from Yahoo's rounding does not move the total. SAR: prices that differ by no more than the rounding count as equal, so they touch the SAR but are not a new high or low | Leaving it as a known limit | When a price falls by exactly its dividend, the adjusted price is unchanged and rounding decided the direction. Between snapshots `20261210` and `20261225` this changed 114 OBV steps (81 tickers) and 211 SAR days (11 tickers), IP left out. With the fix: 0 and 5 (JNJ, 2008) |
| 56 | **Chart price scale (phase 4): split-adjusted, the real quoted prices in today's share units.** Structure levels are drawn as stored; dividend-adjusted overlays (SMA, EMA, Bollinger, Keltner, SAR, Ichimoku) are converted **for display only**: value / adjustment factor. (a) Stored values do not change. (b) Indicators are still calculated on dividend-adjusted prices (decision 29). (c) The factor is the one of decision 51, from the existing function. (d) Charts read curated as well as marts, because candles, volume and dividends exist only in curated. (e) A shifted line uses the factor of the day where it is **drawn**; future days use the latest factor. So the Ichimoku lagging line is the dividend-adjusted close divided by the factor of the day where it is drawn | Dividend-adjusted scale (old prices that never traded; all of them shift with every new dividend; levels become steps); mixing both without conversion | Measured on snapshot `20261225`, last 10 years: without conversion the price is on the wrong side of the SMA 200 on 15.0% of the days; with it, never. Accepted cost: overlays step down on ex-dividend dates (median 0.5%; 12 steps above 5%, the largest KDP 2018-07-10, 84%) |
| 57 | **Chart display choices:** (a) MACD and ATR panels show their % versions. (b) Every ex-dividend date gets a small mark (a dotted line in its own layer since decision 79); large special dividends also show their amount ("large" = from 5% of the price, decision 72). (c) "Performance since the start" shows total return (dividend-adjusted prices) and price return side by side. (d) One price scale per report, no toggle between the two | MACD and ATR in dollars; total return only; a scale toggle (may fit the future app, `EVOLUTIONS.md` E4) | % values need no conversion and are comparable across time and tickers; without marks a special dividend looks like a crash; the two returns differ by the dividends, which explains why total return does not match the candles |
| 58 | **Price axis and opening view.** The price axis opens **linear**, with a button to switch to logarithmic. A chart opens on the **last 10 years**, counted back from the last date, and the user can change the time frame | Logarithmic by default; opening on the full history | The owner reads price increases linearly; 10 years is enough as a first view |
| 59 | **Charts stay standalone Plotly HTML files, and react to the time frame on screen.** When the visible dates change: (a) the vertical price axis refits to the visible data; (b) total return and price return (decision 57) are recalculated between the first and last visible day. A small script inside the HTML does both, from values already in the file. Indicator values never change with the zoom (decision 40) | Streamlit app for now (`EVOLUTIONS.md` E4); performance fixed at 10 years or in fixed periods | An HTML file can be opened and shared without Python or our data. Performance depends on the first date on screen, so it cannot be stored in advance |
| 60 | **Details of the opening view and the axis button.** (a) 10 years = calendar years, counted back from the ticker's own last date. (b) A ticker with less than 10 years opens on all it has (34 of 501 on snapshot `20261225`). (c) Quick buttons for common time frames, as well as free zoom. (d) Only the price panel gets the linear/log button; the other panels stay linear. (e) On the log view, a band at or below zero is left as a gap, never moved to a small positive number. (f) The active axis is written on the chart ("linear scale" or "log scale") | | Some values of the other panels can be negative; no invented values |
| 61 | **First published chart (teaser): one HTML file with a ticker selector and eight companies:** Facebook (Meta), Apple, Amazon, Netflix, Nvidia, Google, Tesla, and Ferguson (added by decision 69). Each one has its **full history** in the file | One file per ticker (repeats the Plotly library in each); a page with one data file per ticker (the folder must stay together); files for all 501 tickers (about 4.3 GB, estimated); cutting the history at 10 years | Well-known names for a teaser; few enough that size does not matter (one file of about 28 MB, estimated) |
| 62 | **Teaser details.** (a) Google = `GOOGL` (Class A). (b) The pipeline still covers every active ticker; only the published chart is limited to the eight. (c) The eight tickers are listed in `config/settings.yaml`. (d) The page opens on Apple; changing ticker returns to the 10-year view. (e) KDP and VZ are used to test the price-scale conversion and are not published. (f) The owner accepts that the prices inside the file become public | `GOOG` (Class C, nearly the same prices) | The first seven pay few or no dividends, so they would not reveal a conversion mistake. Yahoo's terms on redistribution were not checked: to read before publishing |
| 63 | **Panels when the chart opens:** price with SMA 50 and SMA 200; volume with its 20-day average; RSI 14; MACD % (line, signal, histogram; drawn in two parts since decision 76). **Opening view changed by decision 78:** price and volume only. Every other indicator is reached through menus | Price and volume only; six panels (one per question: also ATR % and Chaikin); Bollinger Bands at the start | More panels leave too little height for the price; over 10 years the Bollinger Bands sit almost on top of the price |
| 64 | **Behaviour of the panels and menus.** (a) The price is a line of the close on long views and candles on short ones, switched automatically when there is enough width; a label says which one is showing. (b) The price panel is always visible and the tallest; every other panel can be turned off. (c) Menus are grouped by five questions: direction, speed, size of moves, volume, key levels. (d) RSI, Stochastic, CCI and %B share one panel slot: only one shows at a time (changed by decision 84). (e) Panel choices stay when the ticker changes; only the dates return to 10 years. (f) Support and resistance start hidden | Candles at every range; RSI and Stochastic side by side | 10 years is about 2,500 days, so a candle would get about half a pixel. The four indicators in (d) count as one signal (decisions 43 and 44) |
| 65 | **Reference lines: both kinds are drawn.** Scale lines (part of how the indicator is built): 0 for MACD, ROC and Chaikin; 50 for RSI and MFI; 0 and 1 for %B. Usual levels (conventions, such as RSI 70 and 30), in a fainter style | Scale lines only; usual levels hidden behind a button | Readers expect the usual levels. They are not signals: in the last 10 years RSI 14 was above 70 on 7.7% of the days and Stochastic above 80 on 26.1% (all tickers, snapshot `20261225`) |
| 66 | **Details of the reference lines.** (a) Usual levels: RSI 70/30, Stochastic 80/20, CCI +100/-100, MFI 80/20, ADX 25 (one line only). (b) Labels show only the number: no "overbought", "oversold", "buy" or "sell". (c) No colouring when an indicator passes a level (changed for RSI by decision 76). (d) No reference lines for ATR, historical volatility, Bollinger width, OBV and Accumulation/Distribution. (e) The levels are kept in `config/settings.yaml`, for drawing only; nothing is stored in the marts | A second ADX line at 20; shading beyond the levels | Standard levels, never tuned on past results (decision 42). Colour and words would read as a signal |
| 67 | **Extreme values: panels fit the dates on screen, and no value is ever cut.** (a) Every panel refits when the dates change, not only the price (extends decision 59). (b) RSI, Stochastic, MFI and ADX stay fixed at 0 to 100. (c) MACD, ROC, CCI and Chaikin always include zero; Chaikin fits its data, not its full -1 to 1 range. (d) Volume, ATR and historical volatility start at zero. (e) The exact value appears when pointing at a day | Cutting tall values and marking them (hides real events, needs an invented limit); a log axis on the panels | On the 10-year view only volume suffers for the seven teaser tickers: 99% of its days use 18% (NFLX) to about 42% (typical) of the height; the other panels measured use at least half |
| 68 | **Ichimoku cloud ahead of today: the 26 future trading days come from the NYSE calendar when the chart is built.** Nothing new is stored. (a) Inside the history, the shift counts the ticker's own available days (decision 30); the calendar is used only after the last session. (b) The empty space on the right appears only when Ichimoku is on. (c) The future part has a lighter style and a note: "past values drawn 26 days ahead, not a forecast". (d) The cloud has two neutral colours showing which edge is on top, never red and green. (e) Performance ends at the last real price; the vertical fit includes the cloud | Extending `dim_date` (it holds sessions that happened); stopping the cloud at today | The calendar helper already exists. **Known limit:** unexpected closures are not in the calendar, so the cloud can be off by a day until the next run |
| 69 | **Known data problems are marked on the chart, never hidden,** and **Ferguson (`FERG`) joins the published page as the eighth company** to show it. Three marks: unreliable period = grey shading across all panels with a note; false price drop = vertical line on the day with a note; wrong volume before a spin-off = grey shading on the affected volume panels only. (a) Values stay visible and nothing is recalculated (decision 32). (b) The problems live in one small file edited by the owner, `config/known_data_issues.csv` (ticker, type, start date, end date, note), starting with the cases of decisions 32 and 38 and section 8. (c) The program never adds a problem by itself (decision 17). (d) Notes are plain and factual. (e) Performance figures show a warning when the dates on screen include an unreliable period or a false drop. (f) The false-drop note says that ROC 252 and yearly volatility stay distorted for about a year. (g) Before adding any other company to the page, it is checked for these problems. The page says that no mark means "no known problem", not "verified clean". JCI (false drop) and WDC (volume) are used for testing only, like KDP and VZ | Postponing the marks; hiding the data before a reliable date (`EVOLUTIONS.md` E3); AMCR or SW as the example | The first seven companies have none of these problems. FERG is unreliable before 2021-03-08, which is 42% of its 10-year view, so good and bad periods show side by side (AMCR 25%, SW 75%) |
| 70 | **Support and resistance on the chart: one of each, as known on the last day on screen.** (a) The levels follow the zoom and never use anything from later. (b) Each line starts on the day of its swing and runs to the last visible day. (c) The label gives price, distance and swing date. (d) A level the price has closed through since its confirmation is dashed, with "broken since" in its label. (e) When no level exists, the chart says so and why. (f) A note on the page: "Most recent levels, not the nearest or the strongest". Hidden at the start (decision 64), neutral colours | The full stepped history; leaving them out | The levels change 161 to 285 times in 10 years (published companies). The most recent level can be far away: NVDA's resistance is 72% above its close on 2026-12-24 |
| 71 | **Page summary: a header above the chart, no dashboard.** (a) It shows company name, ticker, last close, change since the previous session, and total and price return for the dates on screen (decisions 57 and 59). (b) The change since the previous session uses quoted closes; on an ex-dividend date a small note says so. (c) The data date is always visible ("As of 24 Dec 2026, source: yfinance"): the date of the data, not of the day the page is opened. (d) Two notes on the page: "Analysis only, not investment advice", and that the companies were hand-picked and do not represent the market. (e) The watchlist dashboard and the indicator states are left for later (`EVOLUTIONS.md` E5) | A table comparing the companies; a dashboard with indicator states | Only facts. Each state would need its own agreed rule, and several would count the same signal more than once (decisions 43 and 44) |
| 72 | **Dividend labels: every dividend gets a small mark; its amount is written on the chart only from 5% of the price.** Smaller amounts appear when pointing at the mark. (a) Size = dividend / previous close, both in quoted prices. (b) The label gives amount and percentage. (c) The limit is kept in `config/settings.yaml`, for drawing only: no price or calculation changes. (d) The marks sit at the bottom of the price panel, small and neutral (changed by decision 79) | From 3%; never writing an amount | The label explains a fall that would look like a crash (KDP 2018, 84%). Only 12 dividends in 10 years are above 5%, in all tickers; none in the published companies. The exact number is a judgement about readability |
| 73 | **Build plan (phase 4), one step per owner "go":** 1 data (`src/viz/chart_data.py`: one company's values on the scale of the chart); 2 first page (ticker selector, the four opening panels, zoom, linear/log button, performance); 3 menus (all other indicators, Ichimoku included); 4 explanations (dividend marks, support and resistance, data problems); 5 close (header, notes, final check, documents). Step 1 is checked with automatic tests; from step 2 on the page is opened in a browser and its numbers are compared with Python's | | The page reacts without Python, so Python tests cannot check that part. The riskiest part (step 2) comes early |
| 74 | **Date axis and colours.** (a) Days without trading are skipped, so Friday sits next to Monday; the speed is tested on Apple in step 2. (b) Each indicator always keeps the same colour, from a palette that colour-blind readers can tell apart. (c) Candles: blue when the day closes higher, orange when it closes lower | Gaps for weekends and holidays; green and red | Green and red are the hardest pair for colour-blind readers, and suggest buy and sell |
| 75 | **First page (build step 2).** `src/viz/build_chart_page.py` writes `reports/technical_indicators.html` from `page_template.html` and `page_script.js` (the behaviour in the browser). (a) The horizontal position of a day is its number in the ticker's list of days, so days without trading take no space. (b) Only the days on screen are drawn, which keeps it fast. (c) Each panel has its own labels directly above it: the colour, name and value of every line it shows, for the day under the mouse (owner request). (d) Every drawn column is already in the file, also the ones of later steps, with 6 significant digits (display only). (e) **Proposed, to be confirmed by the owner:** candles need at least 3 pixels per day; a candle is blue when the day closed at or above its **open**; buttons "Earlier" and "Later"; the linear/log choice stays when the company changes | Plotly's own way of skipping dates (a list of every holiday) | Checked in a browser on all 8 companies: values, dates and returns equal to the stored tables, nothing cut. 26 MB; 0.7 s to load; about 1.7 s for Apple's 46 years, the slowest view |
| 76 | **Blue and orange in the RSI and MACD panels, the same two colours as the candles** (owner request; changes decision 66c for these panels only). (a) RSI background: orange from 70 (transparent) to 100, blue from 30 (transparent) to 0; the strongest point has 82% of the full colour (`strongest_opacity_of_background` in `config/settings.yaml`). (b) MACD has two parts: the difference (MACD minus signal, the stored histogram) and the two lines. In both, the area is blue where MACD is above its signal line and orange where it is below. (c) The RSI and MACD lines are black and the signal line is grey, so they stand out on the colours. (d) No words such as "overbought" or "buy" (decision 66b stands). The other panels get no such colouring | Green and red (first version, disliked by the owner); full-strength colours; grey histogram bars | One pair of colours on the whole page. The position (above or below a line, near 0 or 100) says the same as the colour. **Known limit:** on the RSI, orange marks high values, which come after price rises, while on candles orange marks a fall |
| 77 | **Every panel shows the dates below it** (owner request), the same dates in all panels. The chart is taller to make room (height: decision 78) | One date axis at the bottom of the page | The dates can be read without looking for the lowest panel |
| 78 | **Indicators in layers; the page opens clean** (owner request; replaces the opening panels of decision 63). (a) The page opens with price and volume only. (b) One on/off button per layer: Moving averages (SMA 50 and 200), Average volume (20 days), RSI, MACD (both panels). "Clean" turns all of them off. (c) Hidden panels leave their space to the price; with many panels the chart grows (760 to about 1,080 pixels; 68 pixels between two panels, owner request), so the price never gets too small. (d) A hidden line also loses its label, and the vertical axis fits only what is shown. (e) Layers stay on when the company or the dates change. (f) The other indicators join later as more layers or as part of these (step 3 of decision 73) | Opening with all four panels; hiding volume too | The clean view is the easiest to understand, and each layer has a clear effect |
| 79 | **Dividends are a layer** (owner choice; changes decisions 57b and 72d: off when the page opens, and lines instead of small marks). (a) A "Dividends" button draws a dotted green vertical line over the price panel on every ex-dividend date. (b) Pointing within 5 pixels of a line shows, above the chart: amount, its % of the previous close, previous close, price change that day, and the change without the dividend effect, (close + dividend) / previous close - 1. All in quoted prices. (c) Otherwise that place says how many dividends are on screen, or that there are none. (d) The amount is written on the chart only from 5% of the price (decision 72) | Marks always visible; small grey marks at the bottom of the panel | The clean view stays clean. In the last 10 years the largest dividend of the eight companies is 2.14% (FERG), so a single dividend is almost invisible in the price and needs the figures |
| 80 | **Layer buttons in groups, in the owner's order:** Clean (alone, first), Dividends, Average volume, then "Indicators": Moving averages, RSI, MACD. A thin line separates the groups | One row of equal buttons | Dividends are events and average volume describes the volume; the reader finds the indicators in one place |
| 81 | **Indicators in five menus, one per question** (owner choice; completes decision 80). Row: Clean, Dividends, Average volume, then the menus. Each menu is a list of checkboxes with one sentence of explanation, and its button shows how many are on. **Direction:** moving averages (SMA 50, 200), short averages (SMA 20, EMA 20, 50), MACD, ADX, Parabolic SAR, Ichimoku. **Speed:** RSI 14, Stochastic, CCI, %B, ROC. **Size of moves:** Bollinger Bands, Keltner, ATR, historical volatility, Bollinger width. **Volume:** MFI, Chaikin, OBV, Accumulation/Distribution. **Key levels:** 52-week high and low, support and resistance. (a) RSI, Stochastic, CCI and %B share one panel: choosing one replaces the other (decision 64d; changed by decision 84). (b) RSI 7 is not on the page. (c) The distances to the 52-week high and low are numbers in the label, not lines. (d) No limit on open panels. (e) Built one group at a time, each after a "go": menus with moving averages, MACD and RSI (**done**), Direction (**done**, decision 82), Speed (**done**, decision 83), Size of moves (**done**, decision 87), Volume (**done**, decision 88), Key levels (**done**, decision 89). A menu without indicators yet is greyed out | All 22 choices as visible buttons, one row per group | 22 buttons would be louder than the chart. Accepted cost: one more click for RSI and MACD |
| 82 | **How the Direction group is drawn** (first group of decision 81 to be completed). (a) The colour of an average tells its length (20 violet, 50 green, 200 purple); EMAs are dashed. (b) Parabolic SAR is drawn as brown dots. (c) ADX panel: ADX black, +DI blue, -DI orange, one faint line at 25, fixed 0 to 100 (decision 67b). (d) Ichimoku: conversion blue-green, base dark pink, lagging line dashed grey; the cloud is grey-blue when span A is on top and sand when span B is. (e) The 26 future days appear only with Ichimoku on and the last available day on screen; that part is lighter, with the note of decision 68. Pointing there shows the last real day. (f) The lines on the price have their own label rows, one for averages and SAR, one for Ichimoku | One separate colour per line (nine colours that colour-blind readers cannot tell apart) | Checked on all 8 companies: values equal to the stored tables, 26 future days equal to the NYSE calendar (2026-12-28 to 2027-02-03), nothing cut. **Known limit:** averages and Ichimoku turned on together are hard to read; the colours were checked within each group only |
| 83 | **How the Speed group is drawn** (second group of decision 81 to be completed). (a) RSI, Stochastic, CCI and %B share one panel; the menu says so, and choosing one unchecks the other (changed by decision 84). (b) Stochastic: %K black, %D grey, lines at 20 and 80, fixed 0 to 100. (c) CCI: lines at -100 and 100; the panel always includes 0 and both lines. (d) %B: lines at 0 and 1, always included; values can go outside. (e) Rate of change has its own panel: 21, 63 and 252 days in the colours of the 20, 50 and 200 day averages (short, medium, long), with a line at 0. (f) Only the RSI has the blue and orange background (changed by decision 84) | Colouring the other three like the RSI (not asked) | Checked on all 8 companies: values equal to the stored tables, nothing cut. FERG has 203 days without %B, because its price was frozen (decision 50c) |
| 84 | **RSI, Stochastic, CCI and %B can be shown together, each in its own panel and with the same background** (owner request; replaces decisions 64d, 81a, 83a and 83f, and extends decision 76 to all four). (a) Every indicator on the page can be turned on freely. (b) Background: orange above the upper level, blue below the lower one (RSI 70/30, Stochastic 80/20, CCI 100/-100, %B 1/0), strongest at the edge of the panel, 82% of the full colour (`strongest_opacity_of_background`). (c) CCI and %B have no fixed end, so their panels fit the visible values and always include -200 to 200 (CCI) and -0.5 to 1.5 (%B); the strength of the colour therefore depends on the dates on screen. (d) The level lines are darker, in all panels. (e) They still count as ONE signal in any score (decisions 43 and 44); the menu says that agreement between them is not extra confirmation. (f) No words such as "overbought" (decision 66b stands) | One shared panel, one at a time; plain background for the other three | The owner wants to combine indicators at will. -200/200 and -0.5/1.5 are display choices, not signals |
| 85 | **Pointing at a day works the same in every panel** (bug found by the owner). The day comes from the position of the mouse, not from the points Plotly reports. Every panel keeps at least one line that reacts to the mouse, invisible if needed: candles and coloured areas do not count. The space of the scroll bar is always reserved | Trusting the points of Plotly's event | On the candle view (about 1 year or less), the price panel always showed the last day; "MACD minus signal" did not react at all. **When a panel is added, check that it reacts to the mouse** |
| 86 | **A small box next to the mouse shows the values** (owner request), besides the rows above each panel. (a) On the price panel: date, open, high, low, close, and every line shown on the price. (b) On any other panel: date, close, and the values of that panel. (c) Same values as the rows above, never calculated again. (d) It stays inside the window, never covers the mouse, and is hidden after the last price, while dragging and while scrolling | Values above the panels only | The rows above can be out of view on a tall page |
| 87 | **How the Size of moves group is drawn** (third group of decision 81 to be completed). (a) Bollinger Bands: two violet lines (the colour of the 20-day average, their middle) and a very light fill. (b) Keltner Channels: two dashed pink lines and a very light fill. (c) The middle lines are not drawn: they are SMA 20 and EMA 20, in "Short averages". (d) ATR (% of the price), historical volatility (21 days violet, 252 days purple) and Bollinger width have their own panels, all starting at zero. (e) On the logarithmic scale, a band at or below zero is left as a gap (decision 60e); none of the 8 published companies has one. (f) The menu says that historical volatility is a yearly pace of the daily swings, not the price change (owner request); the value stays yearly | Drawing the middle lines again; blue-green for Keltner (too close to the violet) | Checked on all 8 companies: values equal to the stored tables, nothing cut, every new panel reacts to the mouse |
| 88 | **How the Volume group is drawn** (fourth group of decision 81 to be completed). (a) MFI: fixed 0 to 100, lines at 20, 50 and 80, with the blue and orange background of the RSI (extends decision 84). (b) Chaikin: fits the visible values, always includes zero, with a line there. (c) OBV and Accumulation/Distribution: each fits its visible values, without zero; the title says "only the direction matters" (decision 36). (d) Each one has its own panel | Forcing zero into OBV and A/D (flattens the line, and their level means nothing) | Checked on all 8 companies: values equal to the stored tables, nothing cut, every new panel reacts to the mouse. FERG before March 2021 jumps between extremes because of its unreliable volume: to be marked in step 4 (decision 69) |
| 89 | **How the Key levels group is drawn** (last group of decision 81; step 3 of decision 73 is complete). (a) 52-week high and low: two grey-blue lines on the price; the distance of the close to each is a number in the label and in the value box. (b) Support and resistance follow decision 70: black lines from the day of the swing to the last day on screen, dashed if the price closed on the other side since the level was confirmed. The label gives the date of the **first** such close ("broken on"). (c) The stored value of the last day on screen decides the level; the swing points in the page only add the dates. (d) Their own label row always describes the last day on screen, not the day under the mouse. (e) The price axis always includes the levels (decision 67), even far ones | "Broken since" (the price is back on the right side, so it would mislead); hiding far levels | Checked on all 8 companies: values and 3,053 swing points equal to the stored tables; level, dates and broken state right on 28,472 days |
| 90 | **Known data problems are marked (build step 4, implements decision 69).** (a) `config/known_data_issues.csv` has 14 rows: 5 unreliable periods (FERG, HUBB, AIG, AMCR, SW), 4 false price drops (JCI, EXPE, TMUS, VTR), 4 wrong volumes before a spin-off (DD, WDC, FDX, HON), and FERG's very low volume from 2021-03-08 to 2022-02-28 (owner choice). (b) Three types: `unreliable_period` (grey area on every panel), `false_price_drop` (vertical line on every panel, named on the price panel), `unreliable_volume` (grey area on volume, MFI, Chaikin, OBV and Accumulation/Distribution only). (c) An empty `start_date` means since the first price; both date formats are accepted (decision 25). (d) The page build stops, with the line number, if a ticker, type, date or note is wrong. (e) The marks are always visible, also in the clean view; the note is above the chart and the value box names the problem. (f) A warning next to the returns appears when the dates include an unreliable period, or start before a false drop. (g) The page says that no mark means no known problem, not verified clean | A layer that can be turned off (a warning is easily missed); marking AAPL's 28 days with high = low before November 1985 | Checked with a test page of all 13 companies in the list (not in the project), and on the published page: only FERG has marks. **Known limit:** indicators just after an unreliable period still use its prices (the SMA 200 for 200 days) |
| 91 | **Header and notes (build step 5, implements decision 71).** (a) First row of the page: company name, ticker, last close in USD, and the change since the previous session (amount and %, no colour). Below it: "As of <date> (closing prices), source: yfinance. Analysis only, not investment advice." (b) The header always describes the last day with prices, whatever the dates on screen; total and price return stay in their own row, for the dates on screen. (c) If the last day is an ex-dividend date, the header gives the dividend that lowered the price. (d) "About this page", below the chart, has five notes: not investment advice, companies chosen by hand, where the indicators are, how prices are adjusted, and what a missing mark means | Green and red for the change (decision 74) | Final check on all 8 companies: every kind of value equal to the stored tables, nothing cut in 440 views, nothing loaded from the internet |
| 92 | **Pictures of the page in the README** (owner request: GitHub cannot display the 27 MB file). Three PNG files in `reports/images/`, taken from the real page: `overview` (AAPL, 1 year: moving averages, RSI, MACD), `key_levels` (NVDA, 1 year: Bollinger, support and resistance, volatility), `data_problems` (FERG, 10 years). They are a fixed copy: the build does not update them, so they are taken again when the page changes visibly, and their data date is on each picture | Showing the HTML itself in the README (GitHub does not run scripts there) | About 0.8 MB in total |
| 93 | **Yahoo's terms on sharing data (read on 27 Dec 2026): finding recorded, way forward NOT decided.** (a) Yahoo's Terms of Service (updated 11 Dec 2026) and its help page on data providers do not allow its data to be reproduced or redistributed without written permission; this is not limited to commercial use. (b) So `reports/technical_indicators.html` should not be public; the README pictures are a grey area. (c) The terms also require permission for automated collection, which concerns yfinance itself, even for private use. (d) Until the owner decides, do not publish more of Yahoo's data (no GitHub Pages, no new companies). (e) Plan of a demo page with made-up prices: `EVOLUTIONS.md` E6. A reading of public pages, not legal advice | | Point (f) of decision 62 was agreed before the terms were read |

---

## 5. Universe CSV (`config/universe.csv`)

- Columns: `symbol, name, sector, subsector, active, added_on`
- 503 tickers: 501 `active = TRUE`, 2 `active = FALSE` (TECH and AES, delisted, set by the
  owner on 10 Dec 2026). `added_on = 2026-11-27`, currently stored by Excel as `27/11/2026`
  (decision 25: both formats accepted).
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
├── README.md                  # overview for GitHub visitors
├── CONTEXT.md                 # track history by phase (read right after this file)
├── EVOLUTIONS.md              # possible future evolutions
├── .gitignore                 # ignores .venv, caches, .env
├── requirements.txt           # pinned dependencies (pip freeze)
├── config/
│   ├── universe.csv           # the editable ticker list
│   ├── settings.yaml          # project settings (values only; read via src/common/settings.py)
│   ├── quality_rules.yaml     # data-quality checks, agreed (step 2.2)
│   └── known_data_issues.csv  # known data problems marked on the charts, edited by the owner (decision 90)
├── src/
│   ├── common/                # shared helpers: paths, settings, snapshots, universe,
│   │                          #   trading_calendar, files, table_files, run_logging, markdown_tables
│   ├── ingest/                # getting data in: extract_full_snapshot.py
│   ├── quality/               # data_profiling.py, validate_trading_calendar.py (read-only), quality_checks.py
│   ├── transform/             # build_curated.py: raw -> curated (+ quarantine)
│   ├── indicators/            # build_marts.py: curated -> marts; price_basis.py, data_report.py,
│   │                          #   averages.py (EMA, Wilder), trend.py, momentum.py, volatility.py,
│   │                          #   volume.py, structure.py (swings, 52-week high/low, support/resistance)
│   └── viz/                   # charts -> reports/. chart_data.py (values on the scale of the chart),
│                              #   build_chart_page.py, page_template.html, page_script.js (the page),
│                              #   known_data_issues.py (reads the owner's list of data problems)
├── data/                      # contents git-ignored, folder structure kept (.gitkeep)
│   ├── raw/                   # immutable downloads
│   ├── quarantine/            # rows that failed quality checks, with reason
│   ├── curated/               # clean, typed, deduplicated tables (Parquet)
│   ├── marts/                 # analysis outputs (indicators, dashboard tables)
│   └── meta/
│       ├── logs/              # run logs and failed-tickers reports
│       └── profiling/         # data profiling reports (data_profiling_<TICKER>_<snapshot_id>.md)
├── tests/                     # pytest: quality checks, transform, stale-ticker check, marts, all indicator groups, chart data
└── reports/                   # HTML charts / dashboards (committed to GitHub)
```

**Flow:** `universe.csv -> ingest -> data/raw -> transform -> data/curated -> indicators -> data/marts -> viz -> reports/`.
Each step only reads the output of the step before it, so any step can be re-run alone. One exception:
viz also reads `data/curated` (decision 56).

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
6. Flags STALE tickers in the manifest (decision 24; informational, status unaffected).
7. Sets the manifest status to `COMPLETE` (all saved) or `INCOMPLETE`.

Full log of each run: `data/meta/logs/extraction_run_<run_id>.log`.
The `run_id` is the UTC **start date and time** of the run (`YYYYMMDDTHHMMSSZ`), so a rerun
on the same day never overwrites the logs of an earlier run. Logs are never deleted.

### Settings (in `config/settings.yaml`, sections `source` and `ingest`)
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
  tickers_requested, tickers_succeeded, tickers_failed, failed_tickers,
  most_recent_session_date, stale_tickers, per_ticker_results`.
- `per_ticker_results[ticker]`: `status (SAVED/FAILED), attempts_made, rows_saved,
  first_session_date, last_session_date, fetched_at_utc, data_status (CURRENT/STALE)`.
  (`most_recent_session_date`, `stale_tickers` and `data_status` exist from snapshot `20261210` on.)
- Status meaning: `IN_PROGRESS` (running or crashed, not usable), `INCOMPLETE` (finished with
  failures, not usable), `COMPLETE` (usable).
- **The transform step must read only the most recent snapshot whose manifest is `COMPLETE`.**

### First real runs (29 Nov 2026)
- Snapshot `20261129` comes from **run `20261129T173344Z`** (run 2, ~21 minutes), which
  replaced the folder of run 1 (`20261129T144640Z`) the same day via the clear-first step.
  Both runs: **COMPLETE, 503 saved, 0 failed**, identical row totals.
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
- Yahoo records **spin-offs** as unusual "splits" on the parent and **usually** adjusts its price
  history, so there is no price gap. Checked: WDC (1.323), DD (2.39), FDX (1.241), HON (0.9535),
  IP (1.118). [Certain for these five] So some `split` rows in `fact_corporate_actions` are not
  real splits.
- **Exceptions, with a false drop in `close` on the day:** JCI 2007-07-02 (-60%), EXPE 2011-12-21
  (-51%), TMUS 2013-05-01 (-30%), VTR 2015-08-18 (-24%). Kept as delivered (decision 32):
  indicators around those dates are not reliable. There may be others.
- Which price each indicator uses (close vs adj_close): decided, see decision 29.

---

## 9. Planned scope beyond ingest (from the original project brief; to be discussed step by step)

The data-quality checks, the indicators and the chart page are done (decisions 56 to 91). Anything beyond
them is only direction: discuss theory first.

### Target model (star schema, DuckDB over Parquet, no database server)
- `dim_instrument` (from universe.csv: symbol, name, sector, subsector, active, added_on)
- `dim_date`
- `fact_bars` (ticker, session_date, open, high, low, close, adj_close, volume, snapshot_id), decision 21
- `fact_corporate_actions` (ticker, ex_date, action_type, value, snapshot_id), decision 21
- Indicator tables in `data/marts/`: decision 41 (replaces the earlier `fact_indicators` idea)
- Timestamps in UTC; display in exchange local time.

### Data-quality checks: DONE
Rules in `config/quality_rules.yaml` (decisions 17 to 20).

### Technical indicators: DONE (computed locally with TA-Lib and our own code, decision 47)
- Agreed list: decision 28. Price basis: decision 29.
- Rules: always state parameters (e.g. RSI(14), MACD(12,26,9)); respect warm-up periods
  (no value before enough history); state limitations; compare timeframes for confluence.
- Missing days and frozen prices: decisions 30 to 37.

### Visualisation (phase 4: ideas collected so far, theory first)

**From the original brief:**
- Plotly, standalone HTML in `reports/`.
- Candlesticks + volume panel + overlays (MA, Bollinger) + subplots (RSI, MACD).
- Watchlist dashboard (last price, % change, indicator states, freshness badge
  "As of <date>, source yfinance").
- No gaps for non-trading days (rangebreaks), colour-blind-safe palette, consistent colours
  per indicator.

**Already agreed (rules that the charts must respect):**
- The date range of a chart only filters what is shown. Values come from the full history, so a
  chart is filled from its first day; blanks appear only when a ticker has too little history
  (decisions 39 and 40).
- Standard indicators are read from `data/marts/`. Custom settings, and values that depend on the
  chart's first date, are calculated on the fly and never stored (decision 40): custom settings when
  the chart is generated, performance inside the page (decision 59).
- No Python runs once an HTML report is open: zoom and dates are free, a new setting needs a new
  report, or the future app (`EVOLUTIONS.md` E4).
- Price scale: split-adjusted, overlays converted for display (decision 56). Display choices: decision 57.
- Ichimoku: the cloud is shifted 26 days ahead only when drawing. The lagging line is not stored:
  it is the dividend-adjusted close, drawn further back and converted (decisions 31 and 56).
- Swings, support and resistance are used only from their confirmation date (decision 37).
- OBV and Accumulation/Distribution: show the direction, never compare levels across tickers
  (decision 36).
- RSI, Stochastic, CCI and %B count as one signal in any score (decisions 43 and 44).
- Names, units, settings and price basis can be read from `dim_indicator` (decision 41).

**To decide in phase 4 (proposals and questions, NOT agreed):**
1. ~~Size of a "large" dividend~~: decided (decision 72).
2. ~~Future trading days for the Ichimoku cloud~~: decided (decision 68).
3. ~~Reference lines~~: decided (decisions 65 and 66).
4. ~~Extreme values~~: decided (decision 67).
5. ~~Unreliable periods~~: decided (decision 69).
6. ~~Support and resistance~~: decided (decision 70).
7. ~~Dashboard and "indicator states"~~: not in the teaser (decision 71, `EVOLUTIONS.md` E5).

---

## 10. Open items / pending decisions

1. **Data-quality checks:** DONE, rules in `config/quality_rules.yaml` (decisions 17 to 20),
   implemented in `src/quality/quality_checks.py` (step 2.6).
2. ~~Missing-day handling per indicator~~: DONE (decisions 30 to 37).
3. **Scheduling on Windows 11** (deferred; manual runs for now).
4. **House-cleaning process** for old snapshots and logs (separate, later).
5. ~~Moving settings and shared helpers~~: DONE in step 2.5 (decision 23).
6. ~~`README.md`~~: updated when the indicators phase and the chart page were finished.
7. ~~TECH and AES collapsed to 1 row each in snapshot `20261210`~~: delisted. Owner set both
   to `active = FALSE`; stale-ticker check added to ingest (decision 24); snapshot
   `20261210` re-extracted with 501 tickers.
8. ~~Price-less corporate-action rows~~: decided A (decision 27). HUBB 1977-08-08 (a split
   with no prices) stays in quarantine; its split is not in `fact_corporate_actions`.
9. **Yahoo's prices are in a public repository** (decision 93): the owner decides between the demo page
   (`EVOLUTIONS.md` E6), removing the data, or asking Yahoo for permission.

## 11. Where we stopped

The details of each phase (steps, run results, checks, corrections) are in CONTEXT.md.

| Phase | Status | Details |
|---|---|---|
| 1. Raw extraction | DONE (29 Nov 2026) | CONTEXT.md section 1 |
| 2. Quality and curated data | DONE (10 Dec 2026) | CONTEXT.md section 2 |
| 3. Indicators (curated to marts) | DONE (25 Dec 2026), all seven steps of decision 47 | CONTEXT.md section 3 |
| 4. Visualisation (marts to `reports/`) | DONE (26 Dec 2026), all five steps of decision 73 | CONTEXT.md section 4 |

**Current state of the marts:** built from snapshot `20261225` (last session 2026-12-24); 48
indicator columns for 501 tickers, 4,393,202 rows per daily table, 274,992 swing points, 1.87 GB.
174 pytest tests pass.

**Next:** the owner decides on open item 9 (Yahoo's prices in the public repository). No new phase is
decided. Still to confirm: point (e) of decision 75.
