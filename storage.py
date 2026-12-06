"""Local DuckDB-first storage, with SQLite standard-library fallback.

The fallback allows validation/ingestion on machines before DuckDB is installed.
Both engines use the same minimal schema for Step 1.
"""
from pathlib import Path
import sqlite3
import pandas as pd


def connect(db_path, engine="auto"):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if engine not in {"auto", "duckdb", "sqlite"}:
        raise ValueError("engine harus auto, duckdb, atau sqlite")
    if engine in {"auto", "duckdb"}:
        try:
            import duckdb
        except ImportError:
            if engine == "duckdb":
                raise RuntimeError("DuckDB belum terinstal: pip install duckdb") from None
        else:
            return duckdb.connect(str(path)), "duckdb"
    return sqlite3.connect(str(path)), "sqlite"


def create_tables(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS daily_prices (
        ticker TEXT NOT NULL, trade_date DATE NOT NULL,
        open DOUBLE NOT NULL, high DOUBLE NOT NULL,
        low DOUBLE NOT NULL, close DOUBLE NOT NULL,
        volume_shares BIGINT NOT NULL, trading_value_idr DOUBLE NOT NULL,
        price_basis TEXT NOT NULL, source_id TEXT NOT NULL,
        is_synthetic INTEGER NOT NULL,
        PRIMARY KEY(ticker, trade_date))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS index_prices (
        index_code TEXT NOT NULL, trade_date DATE NOT NULL,
        close DOUBLE NOT NULL, source_id TEXT NOT NULL,
        is_synthetic INTEGER NOT NULL,
        PRIMARY KEY(index_code, trade_date))""")
    conn.commit()


def dataset_flags(conn):
    values = []
    for table in ["daily_prices", "index_prices"]:
        values += [int(r[0]) for r in conn.execute(
            f"SELECT DISTINCT is_synthetic FROM {table}").fetchall()]
    return set(values)


def ingest(conn, prices: pd.DataFrame, benchmark: pd.DataFrame):
    """Append validated data; duplicate primary keys fail rather than overwrite.

    Caller must validate before entering this function.
    """
    create_tables(conn)
    flags = dataset_flags(conn)
    new_flag = int(bool(prices["is_synthetic"].iloc[0]))
    if flags and flags != {new_flag}:
        raise ValueError("Database berisi tipe data berbeda (DEMO/REAL). Gunakan database terpisah.")
    conn.execute("BEGIN TRANSACTION")
    try:
        # Fail early to avoid partial write if existing ticker-date is encountered.
        for ticker, day in prices[["ticker", "trade_date"]].itertuples(index=False, name=None):
            n = conn.execute("SELECT COUNT(*) FROM daily_prices WHERE ticker=? AND trade_date=?", [str(ticker), str(day.date())]).fetchone()[0]
            if n:
                raise ValueError(f"Baris harga sudah ada: {ticker} {day.date()}. Tidak di-overwrite.")
        for code, day in benchmark[["index_code", "trade_date"]].itertuples(index=False, name=None):
            n = conn.execute("SELECT COUNT(*) FROM index_prices WHERE index_code=? AND trade_date=?", [str(code), str(day.date())]).fetchone()[0]
            if n:
                raise ValueError(f"Baris indeks sudah ada: {code} {day.date()}. Tidak di-overwrite.")
        conn.executemany("INSERT INTO daily_prices VALUES (?,?,?,?,?,?,?,?,?,?,?)", [
            (str(x.ticker), x.trade_date.strftime("%Y-%m-%d"), float(x.open), float(x.high),
             float(x.low), float(x.close), int(x.volume_shares), float(x.trading_value_idr),
             str(x.price_basis), str(x.source_id), int(x.is_synthetic))
            for x in prices.itertuples(index=False)
        ])
        conn.executemany("INSERT INTO index_prices VALUES (?,?,?,?,?)", [
            (str(x.index_code), x.trade_date.strftime("%Y-%m-%d"), float(x.close),
             str(x.source_id), int(x.is_synthetic))
            for x in benchmark.itertuples(index=False)
        ])
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def get_summary(conn):
    create_tables(conn)
    n = conn.execute("SELECT COUNT(*), COUNT(DISTINCT ticker), MIN(trade_date), MAX(trade_date) FROM daily_prices").fetchone()
    b = conn.execute("SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM index_prices").fetchone()
    flags = dataset_flags(conn)
    return {"price_rows": n[0], "tickers": n[1], "first_price_date": str(n[2]),
            "last_price_date": str(n[3]), "index_rows": b[0],
            "first_index_date": str(b[1]), "last_index_date": str(b[2]),
            "dataset_type": "SYNTHETIC" if flags == {1} else "REAL" if flags == {0} else "EMPTY" if not flags else "MIXED"}
