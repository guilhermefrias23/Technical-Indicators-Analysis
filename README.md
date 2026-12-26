# Technical Indicators

A local Python pipeline that downloads daily stock data for the S&P 500, stores it in data
layers, calculates technical indicators, and produces technical analysis charts as
standalone Plotly HTML files.

> This is an analysis project, not investment advice. Signals are observations, not buy or
> sell calls.

![The chart page showing Apple over one year: candles with the 50 and 200 day averages, volume, RSI and MACD](reports/images/overview.png)

*The chart page: Apple over one year, with moving averages, RSI and MACD. Data as of 24 Dec 2026, source: yfinance.*

## Status

| Phase | Status |
|---|---|
| 1. Raw extraction (ingest) | **Done**, verified on two real runs (29 Nov 2026: 503 tickers, 0 failed) |
| 2. Transform (raw to quarantine / curated) | **Done**, verified on real data (10 Dec 2026) |
| 3. Technical indicators (curated to marts) | **Done**, verified on two snapshots (25 Dec 2026): 48 indicator columns for 501 tickers |
| 4. Visualisation (marts to `reports/`) | **Done** (26 Dec 2026): one interactive page with eight companies |

## How it works

```
config/universe.csv -> ingest -> data/raw -> transform -> data/curated (+ data/quarantine)
                    -> indicators -> data/marts -> viz -> reports/
```

Each step reads only the output of the step before it, so any step can be re-run alone. One
exception: the charts also read `data/curated/`, for prices, volume and dividends.

- **Source:** yfinance only (no API keys needed). All network calls run locally.
- **Universe:** `config/universe.csv` (503 S&P 500 tickers, 501 active, Yahoo format such as `BRK-B`).
  It is the only place that defines scope. To remove a ticker, set `active = FALSE`
  (never delete the row).
- **Processing:** daily batch, run manually for now (no real-time or intraday data).
- **Full snapshot every run:** the complete daily history (`period="max"`) of every active
  ticker is downloaded each run, because adjusted prices change retroactively.

## The chart page

[reports/technical_indicators.html](reports/technical_indicators.html) is one file (about 27 MB), too big
for GitHub to display. Download it and open it in a browser: it needs no internet connection, no Python and no data files.

- **Companies:** Meta, Apple, Amazon, Netflix, Nvidia, Alphabet, Tesla and Ferguson, each with its full
  history. They were chosen by hand and do not represent the market.
- **Opens clean:** price and volume over the last 10 years. Dividends and all the indicators are turned
  on with buttons and menus, and each menu explains what its indicators show.
- **Follows the dates on screen:** the axes refit, and total return and price return are recalculated.
  Indicator values never change with the zoom.
- **Point at any day** to see its values.
- **Known data problems are marked**, from a list edited by hand (`config/known_data_issues.csv`).
  Ferguson is on the page to show it: its data is unreliable before March 2021.

**Bollinger Bands, volatility, support and resistance** (Nvidia, one year). The support line is dashed
because the price closed below it after it was confirmed:

![Nvidia over one year with Bollinger Bands, support and resistance lines, volume and historical volatility](reports/images/key_levels.png)

**Known data problems** (Ferguson, ten years). The grey areas mark the periods with unreliable data, and
the returns carry a warning:

![Ferguson over ten years with grey areas over the unreliable periods, a note and a warning next to the returns](reports/images/data_problems.png)

The pictures are a fixed copy of the page; only the HTML file is interactive.

The companies, colours and levels are set in `config/settings.yaml` (section `visualisation`).

## Data layers

| Layer | Content |
|---|---|
| `data/raw/` | What yfinance returned, saved as-is, never modified (gzip NDJSON, one file per ticker) |
| `data/quarantine/` | Rows that arrived but failed quality checks, kept with the reason |
| `data/curated/` | One clean, typed, deduplicated version of the facts (Parquet) |
| `data/marts/` | Analysis outputs: one table per indicator group, swing points, and a description of every indicator (Parquet) |
| `data/meta/logs/` | Run logs and failed-ticker reports |

Data files are never committed to Git (only the folder structure, via `.gitkeep`).
`reports/` is committed, since charts are meant to be shared.

## Raw snapshots

- Path: `data/raw/source=yfinance/dataset=bars_1d/snapshot_id=<YYYYMMDD>/`
- **One snapshot per UTC day.** A second run on the same UTC day deletes that day's folder
  first, then downloads everything again.
- Each snapshot has a `_manifest.json` with status `IN_PROGRESS`, `INCOMPLETE` or
  `COMPLETE`. **Only `COMPLETE` snapshots are usable** by later steps.
- Raw record fields: `ticker, session_date, open, high, low, close, adj_close, volume,
  dividends, stock_splits, source, fetched_at_utc`.
- A full snapshot is about 4.4 million rows and about 116 MB compressed; a run takes about
  22 minutes (one ticker at a time, up to 10 attempts each, 2 s pause between tickers).

## Setup and run

Requirements: Python 3.14+. Everything runs inside the project virtual environment
(`.venv/`). Commands below are for PowerShell, from the project root.

Create the environment:
```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

Run the pipeline, in this order:
```powershell
.venv/Scripts/python.exe -m src.ingest.extract_full_snapshot
.venv/Scripts/python.exe -m src.transform.build_curated
.venv/Scripts/python.exe -m src.indicators.build_marts
.venv/Scripts/python.exe -m src.viz.build_chart_page
```
They take about 22 minutes, 2 minutes, 1 minute and a few seconds.

Run the tests:
```powershell
.venv/Scripts/python.exe -m pytest tests
```

Refresh `requirements.txt` after installing a new package:
```powershell
.venv/Scripts/python.exe -m pip freeze | Out-File -FilePath requirements.txt -Encoding ascii
```
(Do not use `pip freeze > requirements.txt` in Windows PowerShell 5.1: `>` writes UTF-16.)

## Project structure

```
Technical Indicators/
├── AGENTS.md            # working rules and decisions log (read first)
├── CONTEXT.md           # track history by phase
├── EVOLUTIONS.md        # alternatives considered for the future
├── README.md            # this file
├── requirements.txt     # pinned dependencies (pip freeze)
├── config/
│   ├── universe.csv     # editable ticker list
│   ├── settings.yaml    # every setting, indicator lengths included
│   ├── quality_rules.yaml  # data-quality checks
│   └── known_data_issues.csv  # known data problems marked on the charts
├── src/
│   ├── common/          # shared helpers
│   ├── ingest/          # extract_full_snapshot.py
│   ├── quality/         # the data-quality checks, and read-only profiling scripts
│   ├── transform/       # build_curated.py: raw -> curated + quarantine
│   ├── indicators/      # build_marts.py: curated -> marts, one module per indicator group
│   └── viz/             # build_chart_page.py: marts + curated -> reports/
├── data/                # git-ignored contents (see Data layers)
├── tests/
└── reports/             # the chart page (HTML), and images/ for this file
```

## Indicators

Calculated on daily bars, over each ticker's full history. TA-Lib calculates most of them; the
project's own code calculates the rest.

| Group | Indicators |
|---|---|
| Trend | SMA 20, 50, 200; EMA 20, 50; MACD 12, 26, 9; ADX 14 with +DI and -DI; Parabolic SAR; Ichimoku 9, 26, 52 |
| Momentum | RSI 7, 14; slow Stochastic 14, 3, 3; CCI 20; ROC 21, 63, 252 |
| Volatility | Bollinger Bands 20, 2; ATR 14; Keltner Channels 20, 10, 2; historical volatility 21, 252 |
| Volume | OBV; Accumulation/Distribution; MFI 14; Chaikin Money Flow 20; average volume 20 |
| Structure | 52-week high and low; support and resistance from confirmed swing points |

- Prices are dividend-adjusted, except for structure, which uses split-adjusted prices.
- An indicator has no value until it has enough history.
- No VWAP: it needs intraday data.
- `data/marts/dim_indicator.parquet` describes every column (settings, unit, price basis, warm-up).

## Planned next

Nothing is decided yet. Ideas are kept in [EVOLUTIONS.md](EVOLUTIONS.md), for example a watchlist
dashboard and an app that reads the data directly.

## Documentation

- [AGENTS.md](AGENTS.md): working rules and the decisions log.
- [CONTEXT.md](CONTEXT.md): detailed history of each phase and where work stopped.
- [EVOLUTIONS.md](EVOLUTIONS.md): alternatives considered but not chosen.
