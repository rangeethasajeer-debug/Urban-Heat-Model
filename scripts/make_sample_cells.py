"""Write fixtures/sample_cells.parquet (fake 2,000-cell feature table).

Run from the repo root:
    python scripts/make_sample_cells.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ml1.config import load_config  # noqa: E402
from ml1.sample_data import make_sample_cells  # noqa: E402


def main() -> None:
    cfg = load_config(ROOT / "config.yaml")
    out = ROOT / cfg["paths"]["sample_table"]
    out.parent.mkdir(parents=True, exist_ok=True)

    df = make_sample_cells(cfg)
    df.to_parquet(out, index=False)

    print(f"Wrote {len(df):,} rows x {df.shape[1]} columns to {out.relative_to(ROOT)}")
    print(f"LST missing (masked): {df['lst_c'].isna().mean():.1%}")
    print(df.describe().T[["mean", "min", "max"]].round(2).to_string())


if __name__ == "__main__":
    main()
