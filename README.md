# Technical Indicators

A local Python pipeline that downloads daily stock data for the S&P 500, stores it in data
layers, calculates technical indicators, and produces technical analysis charts as
standalone Plotly HTML files.

> This is an analysis project, not investment advice. Signals are observations, not buy or
> sell calls.

## Status

| Phase | Status |
|---|---|
| 1. Raw extraction (ingest) | **Done**, verified on two real runs (29 Nov 2026: 503 tickers, 0 failed) |
| 2. Transform (raw to quarantine / curated) | **Next**, at the theory stage (defining data-quality checks). No code yet |
| 3. Technical indicators (curated to marts) | Planned |
| 4. Visualisation (marts to `reports/`) | Planned |

## How it works

```
config/universe.csv -> ingest -> data/raw -> transform -> data/curated (+ data/quarantine)
                    -> indicators -> data/marts -> viz -> reports/
```

Each step reads only the output of the step before it, so any step can be re-run alone.

- **Source:** yfinance only (no API keys needed). All network calls run locally.
- **Universe:** `config/universe.csv` (503 S&P 500 tickers, Yahoo format such as `BRK-B`).
  It is the only place that defines scope. To remove a ticker, set `active = FALSE`
  (never delete the row).
- **Processing:** daily batch, run manually for now (no real-time or intraday data).
- **Full snapshot every run:** the complete daily history (`period="max"`) of every active
  ticker is downloaded each run, because adjusted prices change retroactively.

## Data layers

| Layer | Content |
|---|---|
| `data/raw/` | What yfinance returned, saved as-is, never modified (gzip NDJSON, one file per ticker) |
| `data/quarantine/` | Rows that arrived but failed quality checks, kept with the reason |
| `data/curated/` | One clean, typed, deduplicated version of the facts (Parquet) |
| `data/marts/` | Analysis outputs (indicators, dashboard tables) |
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

Run the extraction:
```powershell
.venv/Scripts/python.exe src/ingest/extract_full_snapshot.py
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
│   ├── settings.yaml    # empty for now (settings live in the script)
│   └── quality_rules.yaml  # empty for now (data-quality checks, next phase)
├── src/
│   ├── common/          # shared helpers (empty)
│   ├── ingest/          # extract_full_snapshot.py
│   ├── transform/       # raw -> curated + quarantine (next phase)
│   ├── indicators/      # curated -> marts (planned)
│   └── viz/             # charts -> reports/ (planned)
├── data/                # git-ignored contents (see Data layers)
├── tests/
└── reports/             # HTML charts and dashboards
```

## Planned scope (direction, not yet decided in detail)

- **Model:** star schema (DuckDB over Parquet, no database server).
- **Indicators:** trend (SMA, EMA, MACD, ADX, Ichimoku, Parabolic SAR), momentum (RSI,
  Stochastic, Williams %R, ROC, CCI), volatility (Bollinger Bands, ATR, Keltner Channels),
  volume (OBV, MFI, Accumulation/Distribution), structure (support/resistance, pivot
  points, 52-week high/low). No VWAP (needs intraday data).
- **Visualisation:** Plotly HTML with candlesticks, volume, overlays and indicator
  subplots, plus a watchlist dashboard.

## Documentation

- [AGENTS.md](AGENTS.md): working rules and the decisions log.
- [CONTEXT.md](CONTEXT.md): detailed history of each phase and where work stopped.
- [EVOLUTIONS.md](EVOLUTIONS.md): alternatives considered but not chosen.
