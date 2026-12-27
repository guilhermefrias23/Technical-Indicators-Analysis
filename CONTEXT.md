# CONTEXT: Track History of the Technical Indicators Project

This file is the **history and reproducibility record** of the project, organised by phase.
Each section describes what was built, what was decided, what was verified, and which
mistakes were already corrected (so they are not reintroduced).

## How to use this file (for humans and AI agents)

1. **Read [AGENTS.md](AGENTS.md) first.** It holds the mandatory working rules (how to reply,
   assumptions, TLDR, venv, paths) and the current decisions log. This file should never
   disagree with AGENTS.md. If it does, **say so explicitly to the project owner (Frias)**,
   quoting both statements, follow AGENTS.md meanwhile, and do not act on the disputed point
   until the owner confirms which one is correct.
2. Read this file to know **what was done, why, and where we stopped**.
3. Read [EVOLUTIONS.md](EVOLUTIONS.md) for alternatives that were considered but not chosen.
4. Do not re-propose anything listed under "Corrections and clarifications" or "Rejected
   alternatives" unless the project owner asks.

Tags used: **[Certain]** (verified on files, code or run output), **[Likely]** (strong
inference), **[Guessing]** (not verified).

---

# 1. RAW DATA EXTRACTION

**Status: DONE and verified on two real runs (29 Nov 2026).** [Certain]
**Next phase: section 2 (Quality and Curated Data Creation), DONE on 10 Dec 2026.**
Note: this section is the record of phase 1 as it was. Later changes to ingest (shared
helpers, settings in `config/settings.yaml`, run as a module, stale-ticker check) are in
section 2; where they differ, section 2 is current (see 2.12).

## 1.1 Summary

- A local Python script, `src/ingest/extract_full_snapshot.py`, downloads the **full daily
  price history** (`period="max"`) of every **active** ticker in `config/universe.csv`
  (503 S&P 500 tickers) from **yfinance**, one ticker at a time.
- Each run writes a **snapshot**: one gzip-compressed NDJSON file per ticker plus a
  `_manifest.json`, under `data/raw/source=yfinance/dataset=bars_1d/snapshot_id=<YYYYMMDD>/`.
- **One snapshot per UTC day.** A second run on the same UTC day **deletes that day's folder
  at the start** and downloads everything again.
- A snapshot is **usable only if its manifest status is `COMPLETE`** (every active ticker saved).
- Logs and failed-ticker reports go to `data/meta/logs/`, named with the **run id**
  (UTC date and time), and are **never deleted** by the script.
- Processing is **daily batch only**. No real-time or intraday data.

## 1.2 Timeline

| When (UTC) | What |
|---|---|
| 26 to 28 Nov 2026 | Planning conversation; ingest design decided (AGENTS.md decisions 1 to 15). Script written. |
| 29 Nov 2026, 14:46 to 15:09 | **First real run** (run id `20261129T144640Z`): COMPLETE, 503 saved, 0 failed. |
| 29 Nov 2026, 15:44 to 18:14 | **Review and consolidation session** (this section): AGENTS.md rules added, inconsistencies fixed, snapshot id changed to date only, clear-first step added, git hygiene. |
| 29 Nov 2026, 17:33 to 17:54 | **Second real run** (run id `20261129T173344Z`), first run with the new logic: COMPLETE, 503 saved, 0 failed. |

## 1.3 Environment and reproducibility

| Item | Value |
|---|---|
| Machine / OS | Windows 11, Windows PowerShell **5.1** (not PowerShell 7) |
| Project folder | `C:/Users/GuilhermeFrias/Desktop/Claude Environment/Technical Indicators` |
| Python | **3.14.3**, inside `.venv/` in the project root (rule: Python 3.14+) |
| Key packages | `yfinance==1.8.0`, `pandas==3.1.1`, `numpy==2.5.5` (22 pinned packages in total) |
| Dependencies file | `requirements.txt` (root), full `pip freeze` output, ASCII encoded |
| Git | branch `main`, remote `origin` = `https://github.com/guilhermefrias23/Technical-Indicators-Analysis.git` |
| API keys | None (yfinance needs none) |

### Commands (PowerShell, from the project root, always through the venv)

Recreate the environment:
```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

Run the extraction:
```powershell
.venv/Scripts/python.exe src/ingest/extract_full_snapshot.py
```

Refresh `requirements.txt` after adding a package:
```powershell
.venv/Scripts/python.exe -m pip freeze | Out-File -FilePath requirements.txt -Encoding ascii
```
Do **not** use `pip freeze > requirements.txt` in Windows PowerShell 5.1: `>` writes UTF-16,
which pip may fail to read. [Certain]

### Git protection

- **Root `.gitignore`:** `.venv/`, `__pycache__/`, `*.pyc`, `.env`.
- **`data/.gitignore`:** `*`, `!*/`, `!.gitignore`, `!.gitkeep`. No data file is ever
  committed, but the folder structure is visible on GitHub through empty `.gitkeep` files in
  `data/raw`, `data/quarantine`, `data/curated`, `data/marts`, `data/meta`, `data/meta/logs`.
  Verified with `git check-ignore` (data files ignored, only `.gitkeep` files are candidates). [Certain]
- **Empty code folders** (`src/common`, `src/transform`, `src/indicators`, `src/viz`, `tests`,
  `reports`) hold a `.gitkeep` until real files arrive. `.gitkeep` is an empty placeholder
  (Git does not store empty folders); `.gitignore` is the list of what Git must NOT upload.
- **`reports/` is committed** to GitHub on purpose (charts are meant to be shared).
- Raw data must never go to GitHub anyway: a snapshot is ~116 MB and GitHub rejects files
  over 100 MB.

## 1.4 Folder structure (current)

```
Technical Indicators/
├── AGENTS.md                  # rules + current decisions (read first)
├── CONTEXT.md                 # this file: track history by phase
├── EVOLUTIONS.md              # alternatives considered for the future
├── README.md                  # empty
├── requirements.txt           # pinned dependencies (pip freeze)
├── .gitignore                 # ignores .venv, caches, .env
├── config/
│   ├── universe.csv           # the editable ticker list (only source of scope)
│   ├── settings.yaml          # empty (settings live at the top of the script)
│   └── quality_rules.yaml     # empty (for the data-quality checks, next phase)
├── src/
│   ├── common/                # shared helpers (empty, .gitkeep)
│   ├── ingest/                # extract_full_snapshot.py
│   ├── transform/             # raw -> curated (+ quarantine). NEXT PHASE (empty, .gitkeep)
│   ├── indicators/            # curated -> marts (empty, .gitkeep)
│   └── viz/                   # charts -> reports/ (empty, .gitkeep)
├── data/                      # contents git-ignored, folder structure kept (.gitkeep)
│   ├── raw/                   # immutable downloads (snapshots)
│   ├── quarantine/            # rows that failed quality checks, with reason
│   ├── curated/               # clean, typed, deduplicated tables (Parquet)
│   ├── marts/                 # analysis outputs
│   └── meta/logs/             # run logs and failed-tickers reports
├── tests/                     # (empty, .gitkeep)
└── reports/                   # HTML charts / dashboards (committed to GitHub)
```

Flow: `universe.csv -> ingest -> data/raw -> transform -> data/curated (+ data/quarantine)
-> indicators -> data/marts -> viz -> reports/`. Each step reads only the output of the
step before it.

## 1.5 Input: `config/universe.csv`

- Columns: `symbol, name, sector, subsector, active, added_on`.
- 503 rows, all `active = TRUE`, all `added_on = 2026-11-27` (ISO text). [Certain]
- 11 GICS sectors, 126 GICS sub-industries, each sub-industry under exactly one sector. [Certain]
- Saved from Excel: **UTF-8 with BOM, CRLF line endings**. Header plus 503 rows, no empty
  columns or trailing empty rows (the old Excel leftovers were cleaned). [Certain]
- Tickers in **Yahoo format** (`BRK-B`, `BF-B`, never `BRK.B`).
- To remove a ticker from scope: set `active = FALSE` (never delete the row).
- The CSV is the **only** place that defines scope (decision 10). The script never drops a
  ticker by itself.

## 1.6 The extraction script: final behaviour

File: `src/ingest/extract_full_snapshot.py`.

### Identifiers
| Name | Format | Example | Used for |
|---|---|---|---|
| `snapshot_id` | UTC **date** of the run start, `YYYYMMDD` | `20261129` | Snapshot folder name, manifest |
| `run_id` | UTC **date and time** of the run start, `YYYYMMDDTHHMMSSZ` | `20261129T173344Z` | Log file and failed-tickers file names |

### Steps, in order
1. **Read `config/universe.csv`** (`utf-8-sig`, all text), drop columns without header
   (`Unnamed: ...`), strip spaces, drop rows with empty `symbol`, keep `active = TRUE`
   (case-insensitive). Stop with an error if an active ticker is duplicated.
   This happens **before** the snapshot folder is touched, so a broken CSV never deletes
   today's snapshot. (The loader still handles Excel leftovers defensively, because Excel
   can add them again when the file is saved.)
2. **Prepare an empty snapshot folder** for today:
   `data/raw/source=yfinance/dataset=bars_1d/snapshot_id=<YYYYMMDD>/`
   (function `clear_and_create_snapshot_folder`).
   - If the folder exists (earlier run of the same UTC day), it is deleted (permanent, no
     Recycle Bin). **`_manifest.json` is deleted first**, so a delete that stops halfway
     never leaves a folder that looks COMPLETE.
   - If Windows blocks the delete (file open in another program), the script **stops with
     an error and downloads nothing**.
   - **Safety guard:** only a folder whose name starts with `snapshot_id=` and sits directly
     inside `data/raw/source=yfinance/dataset=bars_1d/` can be deleted; anything else raises
     an error.
3. **Write `_manifest.json`** immediately with status `IN_PROGRESS`.
4. **For each ticker, one at a time:**
   - `yf.Ticker(symbol).history(period="max", interval="1d", auto_adjust=False, actions=True)`.
   - An empty response counts as a failure (Yahoo may return no rows when throttling).
   - Up to **10 attempts**; wait after a failed attempt = 5 s x attempt number, capped at 60 s.
   - On success: save `<TICKER>.ndjson.gz` immediately (written as `.tmp`, then renamed, so a
     crash never leaves a half-written file that looks valid).
   - On final failure: record it and move on.
   - Update the manifest after every ticker. Wait 2 s before the next ticker.
5. **Write `data/meta/logs/failed_tickers_<run_id>.csv`** (always written; header only if
   nothing failed). Columns: `ticker, error_type, error_message, attempts_made, failed_at_utc`.
6. **Set the manifest status** to `COMPLETE` (all saved) or `INCOMPLETE`.

Full run log: `data/meta/logs/extraction_run_<run_id>.log` (console and file at the same time).

### What the script does NOT do
- Transform data, build curated tables, or calculate indicators.
- Delete snapshots of other days or any log file (future house-cleaning process, decision 13).
- Drop tickers from scope (only the CSV does that).

### Settings (constants at the top of the script)
| Name | Value |
|---|---|
| `maximum_download_attempts_per_ticker` | 10 |
| `seconds_to_wait_per_failed_attempt` | 5 (multiplied by the attempt number) |
| `maximum_seconds_to_wait_between_attempts` | 60 |
| `seconds_to_wait_between_tickers` | 2 |
| `data_source_name` / `dataset_name` | `yfinance` / `bars_1d` |

(Moving these to `config/settings.yaml` is an open item, to confirm with the owner.)

### Raw record schema (one JSON line per ticker per trading day)
`ticker, session_date (YYYY-MM-DD, US trading day), open, high, low, close, adj_close,
volume, dividends, stock_splits, source, fetched_at_utc`.
Column names are the yfinance names in lower snake case; extra columns yfinance may add are
kept and renamed the same way. Values are not modified.

### `_manifest.json`
- Fields: `snapshot_id, status, source, dataset, started_at_utc, finished_at_utc,
  tickers_requested, tickers_succeeded, tickers_failed, failed_tickers, per_ticker_results`.
- `per_ticker_results[ticker]`:
  - `SAVED`: `status, attempts_made, rows_saved, first_session_date, last_session_date, fetched_at_utc`.
  - `FAILED`: `status, attempts_made`.
- **Ticker statuses: only `SAVED` and `FAILED`.** A ticker not yet processed (run still
  going, or crashed) has **no entry at all**; there is no `PENDING` status. [Certain]
- **Snapshot statuses:** `IN_PROGRESS` (running or crashed, not usable), `INCOMPLETE`
  (finished with at least one failure, not usable), `COMPLETE` (every active ticker saved,
  usable). [Certain]

## 1.7 Contract for the next phase (transform)

- Read **only the most recent snapshot whose `_manifest.json` status is `COMPLETE`**.
- Because the folder is cleared at the start of every same-day rerun, a COMPLETE snapshot
  folder contains **exactly** the tickers listed as `SAVED` in its manifest, which are exactly
  the active tickers of `universe.csv` at run time. No stale files from an earlier run. [Certain]
- A folder without `_manifest.json`, or with `IN_PROGRESS` / `INCOMPLETE`, must be ignored.
- Ignore any leftover `*.tmp` file (half-written by a crash).

## 1.8 Run results (evidence)

| | Run 1 | Run 2 |
|---|---|---|
| Run id | `20261129T144640Z` | `20261129T173344Z` |
| Duration | ~22.5 min (14:46:40 to 15:09:15 UTC) | ~21 min (17:33:44 to 17:54:44 UTC) |
| Result | COMPLETE, 503 saved, 0 failed | COMPLETE, 503 saved, 0 failed |
| Total rows | 4,402,125 | 4,402,125 |
| Last session (all tickers) | 2026-11-27 (Friday) | 2026-11-27 (Friday) |
| Snapshot folder | originally `snapshot_id=20261129T144640Z`, renamed to `snapshot_id=20261129` (and `snapshot_id` inside its manifest set to `20261129`; other manifest fields unchanged) | `snapshot_id=20261129` (replaced run 1's folder via the clear-first step; the log shows `WARNING Snapshot folder already exists for today, deleting it first`) |

- Size on disk: 114.2 MiB measured (~116 MB as recorded in AGENTS.md; accepted as equivalent).
- Identical row totals on a Sunday: Yahoo did not revise history between the two runs. [Certain]
- Short histories (spin-offs / recent listings): `VYLR` 41 rows (from 2026-10-01), `HONA` 116
  (2026-06-15), `FDXF` 129 (2026-05-27), `Q` 274 (2025-10-27), `SNDK` 450 (2025-02-13).
  Long-window indicators (e.g. SMA(200)) will not exist for them yet.
- `P` (Everpure) starts 2015-10-06, consistent with the Pure Storage IPO, likely a rename. [Likely]
- Both runs' logs and failed-ticker CSVs are kept in `data/meta/logs/`.

### Tests of the new logic (temporary, with a fake yfinance, in a temp folder; not kept in the repo)
- Same-day rerun with `AAPL, MSFT, XYZ`, then with `AAPL, MSFT` only: folder ended with
  `AAPL`, `MSFT`, `_manifest.json`; `XYZ` was gone. [Certain]
- Safety guard: clearing a non-snapshot folder was refused (`ValueError`). [Certain]
- Locked file: the script stopped with `PermissionError`, and no manifest was left. [Certain]

## 1.9 Decisions taken or changed in this phase

(Full decisions log: AGENTS.md section 4.)

| # | Decision | Rejected alternatives | Reason |
|---|---|---|---|
| 1 (reworded) | Daily batch, once a day | Any non-batch processing (real-time, intraday) | Daily batch is sufficient |
| 12 (changed) | `snapshot_id` = UTC date only; a same-day rerun deletes that day's folder at the start (manifest first), then downloads everything | (a) date+time id with delete of other same-day folders at the end; (b) date+time id, no delete, keep all; (c-original) date-only id overwriting files in place without a delete | (a)/(b) need more disk space; overwriting in place leaves stale files (a ticker deactivated between two same-day runs would stay in the folder) and mixes old and new files after a crash |
| 16 (new) | No VWAP | VWAP and daily approximations (rolling / anchored VWAP) | True VWAP needs intraday data; only daily bars exist |
| - | Log names keep date and time (`run_id`) | Date-only log names | A rerun must never overwrite the logs of the run it replaces |
| - | Read `universe.csv` before clearing the folder | Clear first, then read | A broken CSV must not delete today's snapshot |
| - | Delete `_manifest.json` first when clearing | Plain folder delete | Windows deletes the manifest last; a locked ticker file would leave a folder that looks COMPLETE |
| - | Existing snapshot renamed to the new format | Leave the old name | Consistency |
| - | `reports/` committed to GitHub | Ignore reports | Charts are meant to be shared |
| - | `data/` folder structure visible on GitHub (`.gitkeep`), data files never committed | Fully hidden `data/` | Show the structure, protect the data |

## 1.10 Accepted risks and known limitations

- **Same-day rerun risk (accepted by the owner):** once a rerun starts, the earlier COMPLETE
  snapshot of that day is deleted. If the rerun fails, that day has no usable snapshot until a
  rerun succeeds. Logs show what failed; they cannot restore the deleted data.
- If a delete is blocked by a locked file, part of the old folder may already be gone; the
  manifest is always removed first, so the remains are never treated as usable.
- A run started just before 00:00 UTC and one started just after belong to different
  snapshot days. A run takes ~22 minutes.
- Two runs starting in the same second would share a `run_id` (and log names). Not possible
  in practice (a run takes ~22 minutes).
- Yahoo adjusted prices change retroactively (every new dividend rescales history); this is
  why every run is a full snapshot (decision 5). Yahoo records spin-offs as unusual "splits" on
  the parent and usually adjusts its price history, so there is no price gap. Checked for WDC, DD,
  FDX, HON and IP [Certain for these five]; there are exceptions. (Corrected in phase 3, see C20.)

## 1.11 Corrections and clarifications (do NOT reintroduce)

| # | Wrong / old state | Correct state | Why |
|---|---|---|---|
| C1 | AGENTS.md called itself `CLAUDE.md` and said `AGENTS.md` was empty | `AGENTS.md` is the context file; `CLAUDE.md` does not exist and must not be created | Single source of rules |
| C2 | AGENTS.md (old decision 12 / step 7) promised deleting other same-day snapshots at the END of the run; the code never did it, and the id included the time | Date-only `snapshot_id`, clear-first at the START (see 1.6) | Code and docs now match |
| C3 | "Python 3.11+" | "Python 3.14+" (real: 3.14.3) | Matches the venv |
| C4 | `universe.csv` described with ~17 empty columns and ~53 empty rows | File is clean; description removed; loader still handles them defensively | Remnant of the project start |
| C5 | Proposal to use backslashes for portability | Backslashes are Windows-only. Code uses `pathlib`; docs and commands use forward slashes (`/`) | Forward slashes work on every OS |
| C6 | `pip freeze > requirements.txt` | `pip freeze \| Out-File -FilePath requirements.txt -Encoding ascii` | PowerShell 5.1 `>` writes UTF-16 |
| C7 | Decision 1 mentioned real-time / intraday wording | Batch wording only | Project is daily batch |
| C8 | "VWAP is intraday only, so not applicable" inside the indicator list | Decision 16 "No VWAP" in the decisions log | Rejected alternatives belong in the log |
| C9 | "No calls through Claude", "continue in Claude Code" | "No calls through an AI assistant", "continue with an AI coding assistant" | No tool-specific wording |
| C10 | `.gitkeep` and `.gitignore` confused | `.gitkeep` = placeholder to keep an empty folder; `.gitignore` = what Git must not upload | Clarified |
| C11 | A `__pycache__/*.pyc` file was committed; no root `.gitignore` | Root `.gitignore` added; the `.pyc` deletion is staged for the owner's next commit | Cache files do not belong in Git |
| C12 | Unclear whether the transform should read every file or only manifest `SAVED` tickers | Moot after clear-first: a COMPLETE folder equals its manifest (see 1.7) | Folder, manifest and CSV always match |

## 1.12 Working rules added in this phase (summary; full text in AGENTS.md section 1)

- Start every reply with **"Frias, my incumbent opinion is the following"**.
- Every reply that changed something has a **"TLDR"** section, placed before "Next actions".
- **List every assumption and ask for agreement before implementing.** Never decide alone and
  inform afterwards.
- **All code runs inside `.venv/`.**
- **`requirements.txt`** in the root; refreshed with `pip freeze` every time a new package is needed.
- **Paths:** `pathlib` in code, forward slashes in docs and commands.
- **Daily batch only**; no real-time wording.

## 1.13 Files changed or created in this phase

| File | Change |
|---|---|
| `AGENTS.md` | New rules (1.12); decisions 1, 12 changed; decision 16 added; sections 3, 5, 6, 7, 10 updated; all paths to forward slashes |
| `src/ingest/extract_full_snapshot.py` | Date-only `snapshot_id`, `run_id` for logs, CSV read before folder clearing, new `clear_and_create_snapshot_folder` (manifest first, safety guard, stop on blocked delete), docstring and log messages updated |
| `EVOLUTIONS.md` | Created; entry E1 (snapshot identity options a and b) |
| `CONTEXT.md` | Created (this file) |
| `requirements.txt` | Created from `pip freeze` (22 packages) |
| `.gitignore` (root) | Created |
| `data/.gitignore` | Changed by the owner to keep the folder structure |
| `.gitkeep` files | Created in `src/common`, `src/transform`, `src/indicators`, `src/viz`, `tests`, `reports`, and the six `data/` subfolders |
| `src/viz/` | Folder created |
| `data/raw/.../snapshot_id=20261129T144640Z` | Renamed to `snapshot_id=20261129` (later replaced by run 2) |

## 1.14 Where we stopped

- Raw extraction: **finished, verified, documented.** Pending only the owner's commit and push
  (including the staged `.pyc` deletion), then a check that the `data/` structure shows on GitHub.
- Open items (AGENTS.md section 10): data-quality checks (NEXT, theory first); missing-day
  handling per indicator; scheduling on Windows 11 (deferred); house-cleaning process (later);
  moving settings to `config/settings.yaml` and helpers to `src/common/` (to confirm);
  `README.md` is empty.
- **Next phase: TRANSFORM.** Start with the theory of the data-quality checks (what counts as
  a "bad row": nulls, duplicates, negative prices or volume, OHLC consistency, gaps against
  the NYSE calendar). No parameters, thresholds or code before the owner agrees and says "go".

---

# 2. QUALITY AND CURATED DATA CREATION

**Status: DONE and verified on a real run (10 Dec 2026).** [Certain]
**Next phase: section 3 (Indicators).**

## 2.1 Summary

- Raw data is checked against agreed **data-quality rules** (`config/quality_rules.yaml`),
  then turned into a **curated layer**: four Parquet tables in `data/curated/`, rebuilt from
  the latest COMPLETE raw snapshot on every run.
- A row failing **any** check goes to `data/quarantine/quarantined_rows.csv`, with every raw
  column and the reason. Nothing is dropped silently: rows read = bars + quarantined rows.
- Shared code moved to `src/common/`, every setting to `config/settings.yaml`; scripts now
  run as modules (`python -m src.<folder>.<script>`).
- Ingest gained a **stale-ticker check** after two tickers (TECH, AES) were delisted.
- The phase followed six steps, agreed at the start: 2.1 profile the raw data, 2.2 define
  the checks, 2.3 separate bars from corporate actions, 2.4 design the curated layer,
  2.5 shared helpers and settings, 2.6 build and test.

## 2.2 Timeline

| When (UTC) | What |
|---|---|
| 9 Dec 2026, 17:30 | Phase plan agreed (steps 2.1 to 2.6). |
| 9 Dec 2026, 17:57 | **Step 2.1:** AAPL profiled (snapshot `20261129`). |
| 9 Dec 2026, 18:45 to 19:23 | **Step 2.2:** quality rules drafted and agreed; open items closed. |
| 10 Dec 2026, 09:02 | R17 (trading-day check) validated on all 503 files of `20261129`: 0 rows rejected. |
| 10 Dec 2026, 09:48 to 10:05 | **Steps 2.3 and 2.4** agreed (design only). |
| 10 Dec 2026, 10:09 to 10:48 | **Step 2.5:** `src/common/`, `settings.yaml`, ingest refactored; real run `20261210T102640Z` (503 saved). TECH and AES found with 1 row each. |
| 10 Dec 2026, 11:06 to 11:36 | Stale-ticker check added to ingest; owner set TECH and AES to FALSE; real rerun `20261210T111517Z` (501 saved, 0 stale). |
| 10 Dec 2026, 11:48 to 12:21 | **Step 2.6:** checks module, transform, tests; real transform run `20261210T121921Z`. |
| 10 Dec 2026, 14:35 | Open item 8 decided (decision 27). Phase closed. |

## 2.3 Environment changes

| Item | Value |
|---|---|
| New packages | `pandas_market_calendars==5.7.1` (+ `exchange-calendars`, `korean_lunar_calendar`, `pyluach`, `toolz`), `PyYAML==6.0.4`, `pyarrow==26.0.1`, `pytest==9.2.0` (+ `colorama`, `iniconfig`, `packaging`, `pluggy`, `pygments`) |
| `requirements.txt` | 35 pinned packages (refreshed with `Out-File -Encoding ascii` after each install) |
| `duckdb` | Approved but **deferred** until a step actually uses it |

### Commands (PowerShell, from the project root, always through the venv)

Scripts run **as modules** (dotted path, no `.py`), so they can import `src/common/`:
```powershell
.venv/Scripts/python.exe -m src.ingest.extract_full_snapshot
.venv/Scripts/python.exe -m src.quality.data_profiling
.venv/Scripts/python.exe -m src.quality.validate_trading_calendar
.venv/Scripts/python.exe -m src.transform.build_curated
.venv/Scripts/python.exe -m pytest tests
```

## 2.4 Folder structure (changes only)

```
config/
├── settings.yaml              # every setting (values only)
└── quality_rules.yaml         # the agreed data-quality checks
src/
├── common/                    # paths, settings, snapshots, universe, trading_calendar,
│                              #   files, run_logging, markdown_tables
├── quality/                   # data_profiling.py, validate_trading_calendar.py (read-only),
│                              #   quality_checks.py (the checks)
└── transform/                 # build_curated.py
tests/                         # test_quality_checks.py, test_build_curated.py,
                               #   test_extract_full_snapshot.py
data/
├── curated/                   # 4 Parquet tables + _curated_manifest.json
├── quarantine/                # quarantined_rows.csv
└── meta/
    ├── logs/                  # + transform_run_<run_id>.log
    └── profiling/             # profiling and calendar-validation reports (.gitkeep added)
```
The `.gitkeep` placeholders of `src/common`, `src/transform` and `tests` were removed (real
files arrived).

## 2.5 Step 2.1: profiling (evidence before rules)

- **Why:** rules written without looking at the data set blind thresholds. A read-only
  profiling of **AAPL only** was run (owner: exploratory, not extended to other tickers).
- Script `src/quality/data_profiling.py`; report
  `data/meta/profiling/data_profiling_AAPL_20261129.md` (sections A to L).
- **Findings on AAPL** (11,583 rows, 1980-12-12 to 2026-11-27) [Certain]:
  - no nulls, duplicates, weekend dates, OHLC violations, or prices of zero or below;
  - one row with **zero volume** (1981-08-10, open = high = low = close): a day without trades;
  - gaps of 5 to 7 days are real closures (9/11, Ford mourning day 2007, Hurricane Sandy);
  - the `adj_close / close` ratio "decreases" 5,574 times, all by about 1e-6: float32 rounding;
  - **`close` is split-adjusted** (no split date among the largest moves); dividends are in
    split-adjusted units;
  - the largest move (-51.9% on 2000-09-29) is a real event.

## 2.6 Step 2.2: the data-quality rules (`config/quality_rules.yaml`)

- **General policy:** a row failing **any** check goes to quarantine (decision 18); **no
  plausibility checks** (yfinance values are trusted, decision 17); no numeric tolerance.
- **File-level checks** (a failure **stops the whole run**, decision 20):
  F01 snapshot COMPLETE, F02 file readable, F03 row count = manifest, F04 required columns present.
- **Row-level checks:**

| Id | Check |
|---|---|
| R01 | required values present and not null |
| R02 | numeric columns are JSON numbers (not text, not true/false) |
| R03 | volume is a JSON integer |
| R04 | text columns are JSON strings |
| R05 | ticker = file name, and active in `universe.csv` |
| R06 | `session_date` is exactly `YYYY-MM-DD` and a real date |
| R07 | `source` = `yfinance` |
| R08 | `fetched_at_utc` is exactly `YYYY-MM-DDTHH:MM:SSZ` and real |
| R09 | prices > 0 |
| R10 | volume >= 0 (**zero accepted**) |
| R11 / R12 | dividends / stock_splits >= 0 |
| R13 | high >= low |
| R14 / R15 | low <= open <= high; low <= close <= high |
| R16 | **dropped** (`adj_close <= close`); the id is not reused |
| R17 | `session_date` is an NYSE trading day |
| R18 | `session_date` <= date of `fetched_at_utc` |
| D01 | one row per (ticker, session_date); **every copy** of a duplicate is quarantined |

- **Trading calendar** (decision 19): `pandas_market_calendars`, NYSE, **fixed start
  1962-01-02** (the earliest date in the data; a 50-year window would have cut 85 tickers).
  Python's built-in `calendar` was rejected (weekdays only, no NYSE holidays).
  **One direction only:** each row must fall on a trading day; a trading day without a row
  is not an error and is not reported.
- **R17 validation:** `src/quality/validate_trading_calendar.py` on all 503 files of
  `20261129`: **0 of 4,402,125 rows rejected**; the 16,336 distinct dates equal the 16,336
  NYSE trading days exactly. Repeated on `20261210`: 0 rejected, 16,344 days. [Certain]

## 2.7 Steps 2.3 and 2.4: curated design

- **Bars and corporate actions are separated by column, after the checks** (decision 21):
  the whole raw row is checked first; a passing row feeds both tables.
- **Tables** (one Parquet file each in `data/curated/`, overwritten every run, decision 22):

| Table | Columns | Source |
|---|---|---|
| `fact_bars` | ticker, session_date, open, high, low, close, adj_close, volume, snapshot_id | passing rows |
| `fact_corporate_actions` | ticker, ex_date, action_type (`dividend` / `split`), value, snapshot_id | one row per non-zero value of a passing row (long format) |
| `dim_instrument` | symbol, name, sector, subsector, active, added_on | every row of `universe.csv` (inactive included) |
| `dim_date` | session_date, year, quarter, month, day, weekday, iso_week | NYSE trading days, 1962-01-02 to the last session |

- **Types:** prices float64 as read (no rounding), volume int64, dates as Parquet dates,
  `active` boolean. Dividends stored as Yahoo gives them (split-adjusted units); a split's
  value is its ratio (e.g. 2.0); the date of an action is its ex-date.
- **Quarantine:** `data/quarantine/quarantined_rows.csv` (CSV for easy debugging, owner
  choice), overwritten every run, always written (header only if empty). Columns: every raw
  column + `snapshot_id, failed_check_ids, failure_reasons, quarantined_at_utc`.
  Note: CSV does not keep types; trust `failed_check_ids`, not how a value looks.
- **`_curated_manifest.json`:** snapshot_id, run_id, rows per table, quarantined rows,
  failures per check.

## 2.8 Step 2.5: shared code and settings (decision 23)

- **Problem solved:** every script had its own copy of paths, the snapshot finder and the
  settings; the calendar start was written twice. Copies drift apart over time.
- **`src/common/`:** `paths` (every folder, pathlib), `settings` (loads `settings.yaml`),
  `snapshots` (latest COMPLETE snapshot, raw reader), `universe` (all rows + active filter),
  `trading_calendar`, `files` (write `.tmp` then rename), `run_logging`, `markdown_tables`.
- **`config/settings.yaml`:** sections `source`, `ingest` (retry settings), `calendar`
  (NYSE, 1962-01-02), `curated` and `quarantine` (file names), `profiling`.
  The calendar start lives **only** here; `quality_rules.yaml` points to it.
- **Run as modules** (option a). Rejected: an installable package (`pip install -e .` writes
  a machine-specific path into `requirements.txt`) and `sys.path` lines in each script.
- **Ingest refactored** to use them, behaviour unchanged. Verified: the profiling and
  calendar reports regenerated on `20261129` were **identical** to the earlier ones, and a
  real ingest run produced a COMPLETE snapshot with the same format.

## 2.9 Stale-ticker check in ingest (decision 24)

- **What happened:** in run `20261210T102640Z`, **TECH and AES returned 1 row each** (were
  9,520 and 8,920). They were **delisted**. The snapshot was still COMPLETE, because a
  non-empty response counts as success.
- **Owner's first idea, a "no rows" check, was not enough:** the files were not empty, and
  an empty response cannot be told from throttling, so it stays a FAILURE (10 attempts).
- **The check:** a SAVED ticker whose `last_session_date` is older than the most recent
  `last_session_date` of all SAVED tickers **in the same snapshot** is flagged `STALE`
  (no thresholds, no comparison with previous snapshots, owner requirement).
  Informational: the file is kept and the snapshot can still be COMPLETE.
- **Manifest fields added:** `most_recent_session_date`, `stale_tickers`, and per ticker
  `data_status` (`CURRENT` / `STALE`). A stale ticker is also logged as a WARNING.
- **Proof:** on the old `20261210` manifest it flagged exactly AES and TECH; on `20261129`
  nothing.
- **Owner action:** TECH and AES set to `active = FALSE` in `universe.csv`; snapshot
  `20261210` re-extracted (run `20261210T111517Z`): **COMPLETE, 501 saved, 0 failed, 0 stale,
  4,387,693 rows**. Workflow from now on: a STALE warning, the owner checks yfinance, sets
  `active = FALSE` if delisted.

## 2.10 Step 2.6: build and test (decision 26)

- `src/quality/quality_checks.py`: the checks as functions. At start, the run **stops if
  the check ids in `quality_rules.yaml` differ from the code**. A missing value fails R01
  only, a wrong type R02 to R04 only; the other checks evaluate only valid values (one
  reason per bad value).
- `src/transform/build_curated.py`: latest COMPLETE snapshot, file checks (stop on
  failure), row checks, split into tables, dimensions, **reconciliation** (rows read =
  fact_bars + quarantined, otherwise stop). Nothing is written before that; then all outputs
  are written as `.tmp` and renamed, the curated manifest last.
- `added_on` in `universe.csv` is accepted as `YYYY-MM-DD` or `DD/MM/YYYY` (decision 25),
  because Excel rewrote all 503 values as `27/11/2026`.
- **Tests:** 29 pytest tests on made-up data, all passing (each check, zero volume
  accepted, duplicates, NYSE holidays, a dividend and split on the same day giving 2 rows,
  both `added_on` formats, stop on file failure with nothing written, header-only
  quarantine, stale-ticker check).

## 2.11 Run results (evidence)

Transform run `20261210T121921Z` on snapshot `20261210` (about 2 minutes): [Certain]

| What | Result |
|---|---|
| Rows read from raw | 4,387,693 (501 tickers) |
| `fact_bars` | 4,387,691 rows, 1962-01-02 to 2026-12-09, no duplicate (ticker, date), 112 MB |
| Quarantined | **2 rows** (below) |
| `fact_corporate_actions` | 50,893 (49,390 dividends, 1,503 splits) |
| `dim_instrument` | 503 rows (TECH and AES kept, inactive) |
| `dim_date` | 16,344 trading days |

- AAPL's 5 splits appear with the right dates and ratios (2, 2, 2, 7, 4).
- Quarantined rows:
  - **HUBB 1977-08-08 (R01):** a 4:3 split row with **no prices**. Its split is therefore not
    in `fact_corporate_actions` (decision 27, option A: accepted).
  - **HUBB 2021-05-05 (R14):** open 195.98 below low 196.21 (a Yahoo data error).
- Reports kept: `data_profiling_AAPL_<snapshot>.md` and
  `trading_calendar_validation_<snapshot>.md` for `20261129` and `20261210`.

## 2.12 Decisions taken or changed in this phase

(Full decisions log: AGENTS.md section 4.)

| # | Decision | Rejected alternatives |
|---|---|---|
| 17 | No plausibility checks | Flagging or quarantining large moves |
| 18 | A row failing any check goes to quarantine | Flag-only severity levels |
| 19 | NYSE calendar from `pandas_market_calendars`, fixed start 1962-01-02, one-direction check | Built-in `calendar`; 50-year window; start recomputed each run |
| 20 | File-level failure stops the run; zero volume accepted; R16 dropped | Quarantine the whole file; skip the ticker and reuse old data (`EVOLUTIONS.md` E2) |
| 21 | Bars and actions separated by column, after the checks | Separating before the checks; two action tables |
| 22 | One Parquet per table, overwritten; quarantine as CSV | File per ticker; versions per snapshot; Parquet quarantine |
| 23 | `src/common/`, `settings.yaml`, run as modules | Copies per script; installable package; `sys.path` |
| 24 | Stale-ticker check in ingest (informational) | Zero-rows check; comparing snapshots |
| 25 | `added_on` accepted in two formats | Forcing ISO text |
| 26 | Transform implementation (all-or-nothing, YAML/code id check) | Check logic inside the transform; writing per ticker |
| 27 | Price-less corporate-action rows stay in quarantine | Extracting actions before checks; an "action-only" exception |

**Supersedes section 1** where they differ [Certain]:
- Run commands: `python src/ingest/extract_full_snapshot.py` became
  `.venv/Scripts/python.exe -m src.ingest.extract_full_snapshot` (1.3).
- Ingest settings moved from the top of the script to `config/settings.yaml` (1.6).
- Ingest steps: a "flag STALE tickers" step was added before the final status (1.6).
- Manifest: new fields `most_recent_session_date`, `stale_tickers`, `data_status` (1.6).
- `universe.csv`: 501 active, 2 inactive (TECH, AES); `added_on` stored as `27/11/2026` (1.5).
- Folder structure: see 2.4 (1.4).

## 2.13 Accepted risks and known limitations

- **HUBB 1977-08-08 split** is missing from `fact_corporate_actions` (decision 27). Prices
  are not affected: Yahoo's `close` / `adj_close` already carry the adjustment.
- **Profiling covered AAPL only** (owner decision); other tickers were checked only through
  the rules (and the full-universe R17 validation).
- **Stale check limitation:** if every ticker stopped on the same day, nothing is flagged.
- **R05** quarantines all rows of a ticker that is in a snapshot but no longer active in
  `universe.csv` (visible, intentional).
- **Quarantine CSV** does not keep JSON types (a text "123.4" looks like a number).
- Extra raw columns yfinance might add are kept in raw and quarantine, not in `fact_bars`.
- `fact_bars.parquet` is 112 MB (estimate was "tens of MB"); reads fine.
- Snapshots `20261129` and `20261210` both stay on disk (house-cleaning is later, decision 13).

## 2.14 Corrections and clarifications (do NOT reintroduce)

| # | Wrong / old state | Correct state | Why |
|---|---|---|---|
| C13 | "Use Python's `calendar` package for the trading calendar" | `pandas_market_calendars` (NYSE) | The built-in module has no exchange holidays |
| C14 | "A 50-year calendar window" | Fixed start 1962-01-02 | 85 tickers start before 1976 |
| C15 | "A file with no rows should be an accepted status" | Empty response stays a FAILURE; delistings are caught by the STALE check | Empty is indistinguishable from throttling; TECH/AES had 1 row, not 0 |
| C16 | `quality_rules.yaml` had `action_on_failure` inside the list of file checks (invalid YAML) | `file_level_checks: {action_on_failure, checks: [...]}` | Found when PyYAML was installed (step 2.5); no rule changed |
| C17 | `validate_trading_calendar.py` imported helpers from `data_profiling.py` | Both import from `src/common/` | A one-off script must not be a dependency |
| C18 | "No price-less corporate-action rows exist" (step 2.3, from AAPL only) | One exists: HUBB 1977-08-08 | AAPL is not representative of every ticker |
| C19 | AGENTS.md section 7 said snapshot `20261129` came from run `20261129T144640Z` | It comes from run 2 (`20261129T173344Z`), which replaced run 1 (as section 1.8 says). **Confirmed by the owner; AGENTS.md section 7 fixed** | Flagged at the start of this phase |

## 2.15 Files changed or created in this phase

| File | Change |
|---|---|
| `src/quality/data_profiling.py` | Created (step 2.1), later refactored to `src/common/` |
| `src/quality/validate_trading_calendar.py` | Created (R17 validation), later refactored |
| `src/quality/quality_checks.py` | Created (step 2.6) |
| `src/transform/build_curated.py` | Created (step 2.6) |
| `src/common/*.py` (8 modules) | Created (step 2.5) |
| `src/ingest/extract_full_snapshot.py` | Refactored to `src/common/` and `settings.yaml`; stale-ticker check added |
| `config/quality_rules.yaml` | Written (step 2.2), fixed to valid YAML, calendar moved to settings |
| `config/settings.yaml` | Filled (step 2.5) |
| `config/universe.csv` | TECH and AES set to FALSE (owner) |
| `tests/*.py` (3 files) | Created (step 2.6) |
| `requirements.txt` | Refreshed after each install (35 packages) |
| `AGENTS.md` | Decisions 17 to 27; sections 3, 5, 6, 7, 9, 10, 11 updated |
| `EVOLUTIONS.md` | Entry E2 (skip a corrupted ticker and reuse its last good data) |
| `data/meta/profiling/.gitkeep` | Created |
| `.gitkeep` in `src/common`, `src/transform`, `tests` | Removed |

## 2.16 Where we stopped

- Quality and curated data creation: **finished, verified, documented**, and committed (`b312b7d`).
- Open items (AGENTS.md section 10): missing-day handling per indicator; scheduling
  (deferred); house-cleaning (later); `README.md` is empty.
- **Next phase: INDICATORS** (curated to marts). Start with theory: which price each
  indicator uses (close vs adj_close; range indicators need adjusted high/low), how missing
  days (quarantined rows) are handled per indicator, warm-up periods, and the storage format
  in `data/marts/`. No parameters or code before the owner agrees and says "go".

---

# 3. INDICATORS (CURATED TO MARTS)

**Status: DONE and verified on two snapshots, `20261210` and `20261225` (25 Dec 2026).** [Certain]
**Next phase: section 4 (Visualisation), DONE on 26 Dec 2026.**

## 3.1 Summary

- `src/indicators/build_marts.py` reads the curated layer and builds `data/marts/`:
  **48 indicator columns for 501 tickers**, in five groups (trend, momentum, volatility, volume,
  structure), one row per ticker and day, over each ticker's **full history** (decision 40).
- Also built: `swing_points` (every confirmed swing), `dim_indicator` (one row per column:
  settings, unit, price basis, warm-up) and `indicator_data_report` (missing days and frozen prices).
- **Theory first:** scope, price basis, missing days, frozen prices, warm-up, layout and settings
  were agreed (decisions 28 to 46) before any code. The build then followed seven steps, one
  owner "go" each (decision 47).
- **TA-Lib calculates most indicators; our own code the rest.** Our rules (warm-up, blanks on frozen
  prices) are applied on top. Every stored value was recalculated or compared independently.
- Signals, labels and scores ("overbought", "uptrend") are **not** stored. Settings are standard
  ones, never tuned on past results.

## 3.2 Timeline

| When (UTC) | What |
|---|---|
| 24 Dec 2026 | Theory agreed (decisions 28 to 46) and build plan (47). **Step 1** (base), run `20261224T225742Z`. |
| 25 Dec 2026, 00:56 | **Step 2** (trend), run `20261225T005628Z`. |
| 25 Dec 2026, before step 3 | Decision 47 changed: TA-Lib calculates from step 3 on. |
| 25 Dec 2026, 01:44 | **Step 3** (momentum), run `20261225T014407Z`. |
| 25 Dec 2026, 10:20 | **Step 4** (volatility), run `20261225T102005Z`. |
| 25 Dec 2026, 11:39 | **Correction** of ADX and Parabolic SAR (decision 51), run `20261225T113939Z`. |
| 25 Dec 2026, 11:41 | **Step 5** (volume), run `20261225T114157Z`. |
| 25 Dec 2026, 11:55 | **Step 6** (structure), run `20261225T115531Z`. |
| 25 Dec 2026, 12:14 to 12:24 | **Step 7** (close) starts. Extraction `20261225T121411Z` stops at ticker 208: file refused by Windows (decision 54, C27). |
| 25 Dec 2026, 12:46 to 13:09 | Extraction `20261225T124619Z`: COMPLETE, 501 saved, 0 stale. |
| 25 Dec 2026, 13:10 to 13:12 | Transform `20261225T131008Z`, indicators `20261225T131153Z`. The comparison finds the OBV and SAR defect. |
| 25 Dec 2026, 13:19 | **Correction** of OBV and SAR (decision 55), final run `20261225T131912Z`. Phase closed. |

## 3.3 Environment changes

| Item | Value |
|---|---|
| New package | `TA-Lib==0.8.4` (installed as a ready-made package, nothing compiled by hand) |
| `requirements.txt` | 36 pinned packages |
| `duckdb` | Still not installed: no step has needed it |

```powershell
.venv/Scripts/python.exe -m src.indicators.build_marts
.venv/Scripts/python.exe -m pytest tests
```

## 3.4 Folder structure (changes only)

```
src/
├── common/table_files.py      # safe writing of a set of tables: all replaced, or none
└── indicators/
    ├── build_marts.py         # runs everything: curated -> marts
    ├── price_basis.py         # dividend-adjusted prices, Yahoo's rounding, frozen prices
    ├── data_report.py         # missing days and frozen stretches per ticker
    ├── averages.py            # EMA, Wilder average, the 1% warm-up rule
    └── trend.py, momentum.py, volatility.py, volume.py, structure.py   # one per group
data/marts/                    # 5 indicators_<group> tables, swing_points, dim_indicator,
                               #   indicator_data_report (.parquet), _marts_manifest.json
tests/                         # one file per group, price_basis, table_files, build_marts
```

## 3.5 Design

- **All or nothing:** the run stops if curated has no manifest or does not match it, if a table
  does not have exactly the rows of `fact_bars`, or if the dividend adjustment of a price changes
  without a dividend. Tables are written as `.tmp`, then renamed, the manifest last.
- **Price basis:** dividend-adjusted for everything except structure, which uses the stored
  split-adjusted prices (decision 29). One adjustment factor per period between two dividends (51).
- **Missing days:** the last N **available** days are used (30). Exception: the 52-week high/low
  counts calendar days (37).
- **Frozen prices** (no movement at all) are tested on the stored prices. Indicators without a
  meaningful answer are blank (31, 33, 36); volatility is calculated normally (35).
- **Warm-up:** no value before enough history; indicators with memory wait until their starting value
  weighs less than 1% (39).
- **No future data:** swings are used only from their confirmation date; Ichimoku lines are stored
  unshifted (31, 37).

| Table | Columns | Size |
|---|---|---|
| `indicators_trend` | 19: SMA 20/50/200, EMA 20/50, MACD (6), ADX, +DI, -DI, SAR, Ichimoku (4) | 746 MB |
| `indicators_momentum` | 8: RSI 7/14, Stochastic (2), CCI, ROC 21/63/252 | 355 MB |
| `indicators_volatility` | 10: Bollinger (4), ATR (2), Keltner (2), historical volatility 21/252 | 447 MB |
| `indicators_volume` | 5: OBV, Accumulation/Distribution, MFI, Chaikin, average volume | 212 MB |
| `indicators_structure` | 6: 52-week high/low, distance to each, support, resistance | 102 MB |
| `swing_points` | ticker, swing_type, price, peak_date, confirmation_date | 2 MB |

## 3.6 Run results (evidence)

Final run `20261225T131912Z` on snapshot `20261225`, about 1 minute. [Certain]

| What | Result |
|---|---|
| Rows in each indicator table | 4,393,202, the same as `fact_bars` (11 new days for each of the 501 tickers) |
| Swing points | 274,992 (137,727 highs, 137,265 lows) |
| `dim_indicator` | 48 rows |
| Missing days | 123 (HUBB 122, LMT 1) |
| Frozen days | 34,042 in 254 tickers |
| Total size | 1.87 GB |

## 3.7 How the values were verified

- **148 pytest tests**: numbers worked out by hand, TA-Lib against formulas of our own, and the
  trend group against TA-Lib. One test cuts the history at several dates and checks that no past
  structure value changes.
- **Momentum, volatility, volume, structure:** every stored value of every ticker recalculated with
  a separate formula: identical apart from computer rounding, with the same blanks.
- **Trend:** SMA 200, EMA 50, MACD, ADX, +DI, -DI and SAR compared with TA-Lib for every ticker after
  its first 1,000 days: identical, except HUBB's ADX on 13 days of August 1977 (TA-Lib pauses on
  frozen prices, ours continues underneath). After the correction (51), ADX, +DI, -DI and SAR
  recalculated for every ticker with more than 1,200 days: equal, except 2 dividend days of LUV
  where the check used a looser limit.
- **Old against new snapshot**, on the 4,387,691 shared days: [Certain]
  - high, low and close identical; Yahoo revised only the 9 December volume of 51 tickers;
  - 73 tickers have a new adjustment: 72 a new dividend, and IP (below);
  - structure identical, all 274,577 old swings included;
  - other indicators, apart from IP: price levels shift with the new dividends, percentages and
    0 to 100 values stay the same. The exceptions were OBV and SAR, corrected by decision 55;
  - **IP:** Yahoo had adjusted the prices for the "split" of 7 December (1.118) but not its 259 past
    dividends; in the new snapshot they are. Its adjusted history was wrong before, by up to 28%.
    A full snapshot on every run (decision 5) repaired it.
- **Structure tests proven to work:** four mistakes planted on purpose were all caught.

## 3.8 Decisions taken in this phase

(Full text, with reasons: AGENTS.md section 4.)

| # | Decision | Rejected alternatives |
|---|---|---|
| 28 | Indicator scope, daily bars only | See AGENTS.md |
| 29 | Dividend-adjusted prices, except structure | Unadjusted close everywhere |
| 30 | Missing days: use the last N available days | Averaging fewer days; repeating the previous close |
| 31 | ADX blank on frozen prices; Ichimoku stored unshifted | Storing shifted lines |
| 32 | Irregular source data kept as delivered | Excluding tickers; filling values |
| 33, 34 | RSI, Stochastic, CCI blank on frozen prices, tested on stored prices | Calculating them anyway |
| 35 | Volatility calculated normally on frozen prices | Only price-unit values |
| 36 | Volume rules; OBV and A/D levels never compared across tickers | Ranking by level |
| 37 | Structure rules; swings used only from confirmation | Classic pivots; zones |
| 38 | Spin-off volume stays as delivered | A hand-made correction list |
| 39 | Warm-up: full window, or starting value below 1% | Showing values after N days |
| 40 | Always the full history; the chart range only filters | Calculating on the chart's range |
| 41 | One table per group, one column per indicator | One row per value |
| 42 to 46 | Settings of each group | Tuning on past data |
| 47 | Build plan; TA-Lib from step 3 on | Own code for everything; `ta` |
| 48 to 50 | Implementation of trend, momentum, volatility | See AGENTS.md |
| 51 | Yahoo's rounding must not decide a signal | The daily `adj_close / close` factor |
| 52 | Implementation of volume | MFI as 0 when no money flowed |
| 53 | Implementation of structure | Nearest level; dropping broken or old levels |
| 54 | A refused file replacement is tried again (10 retries, 0.5 seconds apart) | Stopping at the first refusal; no limit |
| 55 | Yahoo's rounding must not decide OBV and SAR either | Leaving it as a known limit |

## 3.9 Accepted risks and known limitations

- **False price drops on four old "splits"** that Yahoo did not adjust properly: JCI 2007, EXPE 2011,
  TMUS 2013, VTR 2015 (24% to 60%). Kept as delivered (decision 32); there may be others.
- **A spin-off can take Yahoo some days to process fully** (IP, 3.7). A snapshot in between holds
  half-adjusted data, and no check detects it.
- **SAR can still depend on rounding in rare cases:** 5 days of JNJ in 2008 (decision 55).
- **Early history is not reliable** for HUBB, AIG, AMCR, SW and FERG (dates in decision 32).
- **Volume before a spin-off** is wrong for DD, WDC, FDX and probably HON (decision 38).
- **Large special dividends** leave old structure levels too high (6 dividends above 5% since 2020;
  GEN, February 2020, 42%).
- **Support and resistance are the most recent levels, not the nearest** (the same one on only 20%
  to 25% of the days since 2020). Resistance is blank on 8.7% of those days, usually because the
  price is above all its past swing highs.
- **Charts:** structure levels and dividend-adjusted overlays use different price bases, so they
  cannot share one price scale over a long history. To solve in the visualisation phase.
- **RSI, Stochastic, CCI and %B say nearly the same thing:** they count as one signal in any later
  scoring (decisions 43 and 44).
- Tables are overwritten on every run; there is no history of past values.

## 3.10 Corrections and clarifications (do NOT reintroduce)

| # | Wrong / old state | Correct state | Why |
|---|---|---|---|
| C20 | "Spin-off parents are generally not adjusted by Yahoo, so a price gap may appear" (1.10) | Yahoo records them as unusual splits and usually adjusts the history. Not always (3.9) | Checked on WDC, DD, FDX, HON and IP; **confirmed by the owner**. "There is no price gap", as a general rule, was wrong too |
| C21 | Parabolic SAR shown from its first reversal (first version of decision 39) | Both possible starts are followed; blank until they agree | In 201 of 501 tickers it still depended on the initial guess |
| C22 | "ADX and SAR are right because they match TA-Lib" | Both received the same wobbling prices; fixed by decision 51 | Yahoo rounds `adj_close`. ADX moved by more than 1 point on 4.0% of the days, SAR by more than 0.1% on 11.9% |
| C23 | Two prices count as equal if they differ by less than 1e-9 | The limit is measured from Yahoo's own rounding | Yahoo rounds the stored prices too |
| C24 | "TA-Lib returns 0 on frozen prices" | RSI returns 50; Stochastic and CCI return 0. All three are blanked | Checked on real calls |
| C25 | "The frozen-price rule removes 401 swings" | It removes 150 | In the other 251 only the high or the low repeated while the price moved: real levels |
| C26 | "`README.md` is empty" (1.14, 2.16, AGENTS.md) | It had content since 30 Nov 2026, but out of date; now updated | Nobody had opened it |
| C27 | Reading `_manifest.json` during an extraction to follow its progress | Follow the log instead | The script replaces the manifest after every ticker; a program reading it at that moment can make Windows refuse. Most likely cause of the failed run `20261225T121411Z` (reproduced in a separate folder, [Likely]) |
| C28 | "Decision 51 solved the rounding problem" | OBV and SAR still had it; completed by decision 55 | It was applied only to ADX and MFI. One snapshot could not show it; comparing two did |

## 3.11 Files changed or created in this phase

| File | Change |
|---|---|
| `src/indicators/*.py` (9 modules) | Created (steps 1 to 6) |
| `src/common/table_files.py` | Created (safe writing moved out of `build_curated.py`) |
| `src/common/paths.py` | Marts folder and manifest name added |
| `src/transform/build_curated.py` | Uses `table_files.py`; rebuilt tables were byte-identical |
| `config/settings.yaml` | Sections `marts`, `indicators` and `file_writing` added |
| `src/common/files.py` | `replace_file` with a limited retry (decision 54), also used by `table_files.py` |
| `tests/` | One test file per group, `test_files.py`, plus `price_basis`, `table_files`, `build_marts` and a shared helper |
| `requirements.txt` | `TA-Lib` added (36 packages) |
| `AGENTS.md` | Decisions 28 to 55; Git rules (no AI attribution); outdated notes removed; section 11 shortened |
| `EVOLUTIONS.md` | Entries E3 ("reliable from" date) and E4 (app that pulls the data) |
| `README.md` | Updated to the current state |
| `src/indicators/.gitkeep` | Removed |

## 3.12 Where we stopped

- Indicators: **finished, verified, documented.** `data/marts/` holds snapshot `20261225`.
- Open items (AGENTS.md section 10): scheduling (deferred); house-cleaning (later).
- **Next phase: VISUALISATION** (marts to `reports/`). Start with theory; the first topic is the
  price basis of the charts (3.9). No parameters or code before the owner agrees and says "go".

---

# 4. VISUALISATION (MARTS TO `reports/`)

**Status: DONE and verified on snapshot `20261225` (26 Dec 2026).** [Certain]
**Open after closing: the page contains Yahoo's prices and the repository is public (4.9).**

## 4.1 Summary

- `src/viz/build_chart_page.py` builds **one HTML file**, `reports/technical_indicators.html` (26.9 MB),
  with eight companies and their full history: AAPL, META, AMZN, NFLX, NVDA, GOOGL, TSLA and FERG.
  It opens without internet, Python or data files.
- **Theory first:** price scale, axis, panels, reference lines, extreme values, Ichimoku, data problems,
  levels, header and dividends were agreed (decisions 56 to 74) before any code. The build then followed
  the five steps of decision 73, with many adjustments requested by the owner after seeing the page.
- **Opens clean** (price and volume, 10 years). Every indicator is turned on with a button or in one of
  five menus: Direction, Speed, Size of moves, Volume, Key levels.
- **Reacts to the dates on screen:** axes refit, total and price return are recalculated. Indicator values
  are only read, never calculated in the browser (decision 40).
- Known data problems are marked from a list edited by the owner (`config/known_data_issues.csv`).
- No signals, labels or scores on the page.

## 4.2 Timeline

| When | What |
|---|---|
| 26 Dec 2026 | Theory agreed (decisions 56 to 74). Commit `d07b8e6` (18:57 UTC). |
| 26 Dec 2026 | **Step 1** (data) and **step 2** (first page). Owner requests: labels next to each panel, blue and orange, dates under every panel, layers, dividends as lines, five menus (75 to 81). |
| 26 Dec 2026 | **Step 3**, menu by menu: Direction, Speed, Size of moves, Volume, Key levels (82 to 89). Mouse bug found by the owner and corrected (85); box next to the mouse (86). Commit `0d275e7` (23:29 UTC), with steps 1 to 3 complete. |
| 26 Dec 2026 | **Step 4** (known data problems, 90) and **step 5** (header, notes, README, final check, 91). Commit `2be9a45` (23:52 UTC). |
| 26 Dec 2026, 23:56 UTC | Pictures in the README (92), commit `f4408e6`, pushed. |
| 27 Dec 2026 | Yahoo's terms read (93). Demo page planned (`EVOLUTIONS.md` E6). |

## 4.3 Environment changes

| Item | Value |
|---|---|
| New packages | `plotly`, and `narwhals`, which it needs |
| `requirements.txt` | 38 pinned packages |

```powershell
.venv/Scripts/python.exe -m src.viz.build_chart_page
.venv/Scripts/python.exe -m pytest tests
```

## 4.4 Folder structure (changes only)

```
config/known_data_issues.csv   # known data problems, edited by the owner (14 rows)
src/viz/
├── chart_data.py              # one company's values on the scale of the chart
├── known_data_issues.py       # reads and checks the list of data problems
├── build_chart_page.py        # writes the page
├── page_template.html         # structure and style of the page
└── page_script.js             # everything that happens in the browser
reports/
├── technical_indicators.html  # the page
└── images/                    # three pictures for the README
tests/                         # test_chart_data, test_build_chart_page, test_known_data_issues
```

## 4.5 Design

- **Price scale:** quoted, split-adjusted prices. Dividend-adjusted lines are divided by the adjustment
  factor of the day where they are drawn, for display only (56). Stored values do not change.
- **Reads curated and marts,** and stops if the marts were not built from the current curated layer.
- **Horizontal axis:** the position of a day in the company's own list of days, so days without trading
  take no space (75). Only the days on screen are drawn, which keeps the page fast.
- **Price:** a line on long views, candles when each day has at least 3 pixels (64, 75).
- **Vertical axes** fit what is shown and never cut a value; RSI, Stochastic, MFI and ADX stay at 0 to 100 (67).
- **Colours:** blue and orange instead of green and red, checked with a colour-blindness tool within each
  group of lines (74, 76). The colour of an average tells its length; dashes mark an EMA (82).
- **Ichimoku:** the cloud continues 26 NYSE trading days after the last price, lighter and with a note (68).
- **Support and resistance:** as known on the last day on screen, never using later data (70, 89).
- **Mouse:** the day comes from the position of the mouse; every panel has at least one line that reacts (85).
- **Values in the file** have 6 significant digits, for display only.

## 4.6 Run results (evidence)

| What | Result |
|---|---|
| Page | 26.9 MB, 8 companies, snapshot `20261225` (last session 2026-12-24) |
| Tests | 174 pass (148 at the end of phase 3) |
| Slowest view measured | About 2.6 seconds: AAPL, 46 years, every indicator then built turned on (Volume step) |
| Pictures | 3 files, about 0.8 MB |

## 4.7 How the page was verified

Python tests cannot check what the browser does, so the page was also checked in a browser. The checking
scripts were temporary and are not in the repository. [Certain]

- **Values:** prices, volume and every indicator in the file compared with the stored tables for all 8
  companies: equal within the 6 digits kept. The 3,053 swing points and the 26 future days also match.
- **Final check:** 440 views (company, 1 or 10 years, scale, indicators), with nothing cut or missing, and 102
  mouse positions, all on the right day. Nothing is loaded from the internet.
- **Support and resistance:** level, date and "broken" state recalculated separately on 28,472 days: equal.
- **Known data problems:** all 14 rows checked on a temporary page with their 13 companies (182 views, 910
  mouse positions).
- **README pictures:** opened on GitHub without signing in; all three load.

## 4.8 Decisions taken in this phase

(Full text, with reasons: AGENTS.md section 4.)

| # | Decision | Rejected alternatives |
|---|---|---|
| 56, 57 | Quoted price scale; MACD and ATR in %; total and price return side by side | Dividend-adjusted scale; mixing both |
| 58 to 60 | Linear axis with a log button; opens on 10 years; standalone HTML that reacts to the zoom | Log by default; Streamlit for now |
| 61, 62, 69 | One file with eight companies; FERG added to show bad data | One file per ticker; all 501 tickers |
| 63, 64, 78 | Panels and layers; the page opens with price and volume only | Four or six panels at the start |
| 65 to 67 | Reference lines without words such as "overbought"; no value is ever cut | Hiding or cutting extremes |
| 68, 70 | Ichimoku future days; support and resistance on the last day on screen | Stopping the cloud today; full stepped history |
| 71, 91 | Header and notes with facts only | A dashboard (`EVOLUTIONS.md` E5) |
| 72, 79 | Dividends as a layer of dotted lines; amount written from 5% of the price | Always visible marks |
| 73 to 75 | Build plan, colours, first page | Green and red |
| 76, 77 | Blue and orange in RSI and MACD; dates under every panel | Green and red |
| 80, 81 | Button groups and five menus | 22 visible buttons |
| 82, 83, 87 to 89 | How each group is drawn | See AGENTS.md |
| 84 | RSI, Stochastic, CCI and %B can be shown together, with the same background | One shared panel |
| 85, 86 | Pointing works in every panel; box next to the mouse | Trusting the points Plotly reports |
| 90 | Known data problems marked, always visible | A layer that can be turned off |
| 92 | Pictures in the README | Showing the HTML on GitHub (not possible) |
| 93 | Yahoo's terms: finding recorded, way forward open | |

## 4.9 Accepted risks and known limitations

- **NOT accepted, open:** Yahoo's terms do not allow redistribution without permission. The page and the
  pictures are in a public repository, in commits `0d275e7`, `2be9a45` and `f4408e6`. Plan: `EVOLUTIONS.md` E6.
- **Indicators just after an unreliable period** still use its prices (the SMA 200 for 200 days). The page
  does not say so.
- **Many lines at once are hard to read:** averages with Ichimoku, or any band over 10 years.
- **Four coloured panels that agree look like strong evidence, but are one signal** (43, 44). The menu says so.
- **An unexpected market closure** can move the future part of the cloud by a day until the next run (68).
- **The README pictures are a fixed copy.** The build does not update them.
- **"No mark" means no known problem,** not verified clean. NVDA's rise of 31.5% on 23 Nov 2026 has high volume
  and looks real, but its reason was not confirmed.

## 4.10 Corrections and clarifications (do NOT reintroduce)

| # | Wrong / old state | Correct state | Why |
|---|---|---|---|
| C29 | The day under the mouse was taken from the points Plotly reports | Taken from the position of the mouse (85) | On candles, the price panel always showed the last day. **Found by the owner** |
| C30 | A panel made only of coloured areas, or without any value on screen, did not react to the mouse | Every panel has an invisible line that reacts | Areas and candles do not count for the mouse. Check it whenever a panel is added |
| C31 | "The charts cannot show levels and adjusted averages on one scale" (3.9) | Solved by decision 56 | The adjusted lines are converted for display |
| C32 | "The page can be published, the owner accepts that the prices become public" (62f) | Yahoo's terms do not allow it without permission (93) | The terms were read only after publishing. Read the terms of a source **before** sharing its data |

## 4.11 Files changed or created in this phase

| File | Change |
|---|---|
| `src/viz/` (3 modules, template, script) | Created; `.gitkeep` removed |
| `config/known_data_issues.csv` | Created |
| `config/settings.yaml` | Section `visualisation` added |
| `src/common/paths.py` | Reports folder and list of data problems added |
| `reports/technical_indicators.html`, `reports/images/` | Created |
| `tests/` | `test_chart_data.py`, `test_build_chart_page.py`, `test_known_data_issues.py` |
| `requirements.txt` | `plotly` and `narwhals` added |
| `AGENTS.md` | Decisions 56 to 93; sections 3, 6, 9, 10 and 11 updated |
| `EVOLUTIONS.md` | Entries E5 (dashboard) and E6 (demo page); notes in E3 and E4 |
| `README.md` | Chart page section, pictures, current state |

## 4.12 Where we stopped

- Visualisation: **finished, verified, documented.** The page shows snapshot `20261225`.
- **Most urgent:** decide what to do with Yahoo's prices in the public repository (4.9, `EVOLUTIONS.md` E6).
  Until then, making the repository private was recommended to the owner.
- Still to confirm by the owner: point (e) of decision 75.
- Open items (AGENTS.md section 10): scheduling (deferred); house-cleaning (later).
- **Next phase: not decided.** Ideas are in `EVOLUTIONS.md`.
