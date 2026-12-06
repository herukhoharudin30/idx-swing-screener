import pandas as pd
import pytest
from idxscreener.demo_data import generate_demo
from idxscreener.validation import validate_prices, validate_index
from idxscreener.storage import connect, ingest, get_summary


def test_sqlite_fallback_ingestion_and_duplicate(tmp_path):
    p,b = generate_demo(tmp_path)
    _, prices = validate_prices(pd.read_csv(p))
    _, index = validate_index(pd.read_csv(b))
    conn, engine = connect(tmp_path/"test.sqlite", "sqlite")
    try:
        ingest(conn, prices, index)
        summary = get_summary(conn)
        assert summary["price_rows"] == 1600
        assert summary["index_rows"] == 320
        assert summary["tickers"] == 5
        assert summary["dataset_type"] == "SYNTHETIC"
        with pytest.raises(ValueError, match="Tidak di-overwrite"):
            ingest(conn, prices, index)
        assert get_summary(conn)["price_rows"] == 1600
    finally:
        conn.close()
