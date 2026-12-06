"""Deterministic synthetic OHLCV for pipeline tests; not BEI market data."""
from pathlib import Path
import numpy as np
import pandas as pd


def generate_demo(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261205)
    # Weekdays != official BEI trading calendar; never use as real market dates.
    dates = pd.bdate_range(end="2026-11-27", periods=320)
    rows = []
    for idx, ticker in enumerate(["DEMO_A", "DEMO_B", "DEMO_C", "DEMO_D", "DEMO_E"]):
        prev_close = 650 + idx * 410
        drift = [0.0006, -0.0002, 0.0001, 0.0010, -0.0004][idx]
        sigma = [0.016, 0.022, 0.014, 0.029, 0.020][idx]
        for date in dates:
            op = max(10, prev_close * (1 + rng.normal(0, sigma * 0.35)))
            cl = max(10, op * (1 + rng.normal(drift, sigma)))
            hi = max(op, cl) * (1 + rng.uniform(0.001, sigma))
            lo = min(op, cl) * (1 - rng.uniform(0.001, sigma))
            vol = int(rng.lognormal(mean=14.6 + idx * 0.08, sigma=0.45))
            # Approximate synthetic traded value for UI testing only.
            val = vol * ((op + cl) / 2)
            rows.append([ticker, date.strftime("%Y-%m-%d"),
                        round(op, 3), round(hi, 3), round(lo, 3), round(cl, 3),
                        vol, round(val, 2), "RAW", "SYNTHETIC_SEED_20261205", True])
            prev_close = cl
    pd.DataFrame(rows, columns=["ticker", "trade_date", "open", "high", "low", "close", "volume_shares", "trading_value_idr", "price_basis", "source_id", "is_synthetic"]).to_csv(out / "prices_demo.csv", index=False)

    ix_rows = []
    val = 7000.0
    for date in dates:
        val = max(100, val * (1 + rng.normal(0.00015, 0.008)))
        ix_rows.append(["IHSG", date.strftime("%Y-%m-%d"), round(val, 4),
                        "SYNTHETIC_SEED_20261205", True])
    pd.DataFrame(ix_rows, columns=["index_code", "trade_date", "close", "source_id", "is_synthetic"]).to_csv(out / "ihsg_demo.csv", index=False)
    return out / "prices_demo.csv", out / "ihsg_demo.csv"
