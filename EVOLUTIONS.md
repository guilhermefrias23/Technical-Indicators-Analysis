# Evolutions

Possible future evolutions of the pipeline. Nothing here is decided or implemented.
Each entry records an alternative that was considered, so it can be picked up later.
The current, agreed behaviour is always the one described in [AGENTS.md](AGENTS.md).

---

## E1. Snapshot identity when the data is pulled more than once per UTC day

### Current behaviour (decided, option c)
- The `snapshot_id` is the **UTC date only** (`YYYYMMDD`, e.g. `20261129`).
- A second run on the same UTC day writes a full new snapshot **into the same folder**,
  overwriting the ticker files one by one. There is no delete step.
- Run logs and failed-tickers reports keep the **date and time** of the run in their names,
  so a rerun never overwrites the logs of an earlier run.
- Known risk: if the rerun crashes halfway, the earlier COMPLETE snapshot of that day is
  already partly overwritten and is no longer usable until a rerun finishes. The logs show
  what failed, but they cannot restore the overwritten data.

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
