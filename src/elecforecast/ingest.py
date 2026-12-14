"""EPİAŞ verisini çekip data/raw altına parquet olarak kaydeder.

Kullanım:
    python -m elecforecast.ingest --start 2022-01-01
    python -m elecforecast.ingest            # var olan dosyanın kaldığı yerden devam eder

Dosya zaten varsa yalnızca son kayıttan sonrası çekilir ve eklenir.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from .config import DATA_RAW, TIMEZONE
from .epias import EpiasClient

DATASETS = {
    "consumption": "realtime_consumption",
    "ptf": "mcp",
}
DEFAULT_START = "2022-01-01"


def update_dataset(client: EpiasClient, name: str, start: pd.Timestamp, end: pd.Timestamp, out_dir: Path) -> pd.DataFrame:
    path = out_dir / f"{name}.parquet"
    old = pd.read_parquet(path) if path.exists() else None
    if old is not None and not old.empty:
        start = max(start, old["timestamp"].max() + pd.Timedelta(hours=1))
    if start >= end:
        print(f"[{name}] güncel, yeni veri yok")
        return old

    new = getattr(client, DATASETS[name])(start, end)
    df = new if old is None else pd.concat([old, new])
    df = df.drop_duplicates("timestamp").sort_values("timestamp").reset_index(drop=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    print(f"[{name}] +{len(new)} satır -> toplam {len(df)} ({path.name})")
    return df


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--start", default=DEFAULT_START, help="başlangıç tarihi (YYYY-MM-DD)")
    p.add_argument("--end", default=None, help="bitiş tarihi, hariç (varsayılan: şimdi)")
    p.add_argument("--only", choices=list(DATASETS), help="yalnızca bu veri setini çek")
    args = p.parse_args(argv)

    start = pd.Timestamp(args.start, tz=TIMEZONE)
    end = pd.Timestamp(args.end, tz=TIMEZONE) if args.end else pd.Timestamp.now(tz=TIMEZONE).floor("h")

    client = EpiasClient()
    for name in [args.only] if args.only else DATASETS:
        update_dataset(client, name, start, end, DATA_RAW)


if __name__ == "__main__":
    main()
