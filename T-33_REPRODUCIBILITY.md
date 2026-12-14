# T-33 (UHM-77): reproducibility testing

Goal: two clean runs with the same code, image, inputs and configuration give identical agreed outputs, with evidence.

## Files (all new; no existing file was changed)

| File | Purpose |
|---|---|
| `scripts/run_ml1_modelling.py` | Proposed headless run (notebook sections 7-9). Calls `ml1.pipeline.run_pipeline`, which writes the run report, predictions, maps, feature importance and block files into `--out-dir`. Group A may use it as the container entry point or replace it. |
| `scripts/compare_runs.py` | The comparison harness and CLI. Works on any two run folders that hold the same artifacts. |
| `tests/test_reproducibility.py` | pytest: harness checks, two real runs on the fixture, and a negative control. |

## What counts as identical

- Predictions are matched by stable ID (`cell_id`, then `block_id`), never by row order. IDs, columns, values and null positions must match.
- Held-out metrics (`rmse`, `mae`, `r2`, `n`, `n_test`) and every other report field must match exactly (tolerance defaults to 0).
- `created_utc` is the only report field skipped by default. Every skipped field and any tolerance is written to the evidence and flagged as needing team approval.
- The feature importance table is matched by `feature`. Maps (`.png`) are not compared.
- `*.geojson` block exports are matched by `block_id` (properties and geometry). Artifacts present in only one run are a failure.

## What keeps runs identical

- The seed in `config.yaml` fixes the folds and the Random Forest.
- Models are fitted on all cores but predict on one (tuning scores included). With several cores the trees' outputs are added in a varying order, which changed the last digits (about 1e-14) between two identical runs.
- Baseline and Random Forest are scored on the same cells (target and all features present), so their metrics compare directly.

## Run it

```bash
pip install -r requirements.lock.txt
python -m pytest tests/test_reproducibility.py -q          # about 10 s, uses fixtures/sample_cells.parquet
```

Two runs on the fixture, then compare (smoke test, not results):

```bash
python scripts/run_ml1_modelling.py --out-dir runs/run_a --fixture --fast
python scripts/run_ml1_modelling.py --out-dir runs/run_b --fixture --fast
python scripts/compare_runs.py runs/run_a runs/run_b --out evidence/T-33_comparison
```

Real acceptance run (needs `data/snapshot_<tag>.parquet`, `data/snapshot_<tag>.json` and the dissemination area Shapefile from the shared drive, and `snapshot.tag` set in `config.yaml`). Run it inside Group A's image, each run in a fresh container (`docker run --rm`) writing to an empty folder. Replace the placeholders with Group A's documented build and run commands:

```bash
docker run --rm -v <shared-drive>/data:/app/data:ro -v "$PWD/runs/run_a:/app/runs/run_a" <image> \
    python scripts/run_ml1_modelling.py --out-dir runs/run_a
docker run --rm -v <shared-drive>/data:/app/data:ro -v "$PWD/runs/run_b:/app/runs/run_b" <image> \
    python scripts/run_ml1_modelling.py --out-dir runs/run_b

python scripts/compare_runs.py runs/run_a runs/run_b \
    --config config.yaml --snapshot data/snapshot_<tag>.parquet --out evidence/T-33_comparison
```

Exit code 0 = identical, 1 = differences (escalate, do not edit the evidence), 2 = bad input.
Attach `evidence/T-33_comparison.md` and `.json` to the PR and the Jira card.

## Options

- `--n-jobs` sets the cores used for fitting (default all); it does not change the results.
- `--models baseline,rf,xgb` and `--fast` (small models, no tuning) on the run script. A tuned `baseline,rf` run took about 3 min 20 s on the 2,000-row fixture on one CPU; expect much longer on the real snapshot.
- `--rtol/--atol`, `--volatile-key KEY`, `--exclude GLOB` on the compare script. Use them only with team approval.
- Keep `runs/` out of git (add it to `.gitignore`).
