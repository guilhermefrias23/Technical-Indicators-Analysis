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
**Next phase: transform (raw to quarantine / curated), at the theory stage. No transform code exists.**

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
  why every run is a full snapshot (decision 5). Spin-off parents are generally not adjusted
  by Yahoo (e.g. HON -> HONA, FDX -> FDXF, DD -> Q), so a price gap may appear. [Likely]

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
