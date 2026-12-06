import pandas as pd
from idxscreener.demo_data import generate_demo
from idxscreener.validation import validate_prices, validate_index, validate_pair


def test_demo_files_validate(tmp_path):
    p, b = generate_demo(tmp_path)
    rp, prices = validate_prices(pd.read_csv(p))
    ri, index = validate_index(pd.read_csv(b))
    errs, _ = validate_pair(prices, index)
    assert rp.valid, rp.errors
    assert ri.valid, ri.errors
    assert not errs, errs
    assert len(prices) == 1600
    assert len(index) == 320


def test_reject_invalid_high(tmp_path):
    p, _ = generate_demo(tmp_path)
    df = pd.read_csv(p)
    df.loc[0, "high"] = df.loc[0, "low"] - 10
    report, _ = validate_prices(df)
    assert not report.valid
    assert any("High" in e for e in report.errors)


def test_reject_duplicates(tmp_path):
    p, _ = generate_demo(tmp_path)
    df = pd.read_csv(p)
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)
    report, _ = validate_prices(df)
    assert any("Duplikat" in e for e in report.errors)


def test_reject_future_data_mix(tmp_path):
    p,b = generate_demo(tmp_path)
    df = pd.read_csv(p)
    ix = pd.read_csv(b)
    ix["is_synthetic"] = False
    _, cp = validate_prices(df)
    _, ci = validate_index(ix)
    errs,_ = validate_pair(cp,ci)
    assert any("sintetis/asli" in e for e in errs)


def test_reject_adjusted_price_in_step1(tmp_path):
    p,_ = generate_demo(tmp_path)
    df = pd.read_csv(p)
    df["price_basis"] = "ADJUSTED"
    report,_ = validate_prices(df)
    assert not report.valid


def test_reject_invalid_date(tmp_path):
    p,_ = generate_demo(tmp_path)
    df = pd.read_csv(p)
    df.loc[0, "trade_date"] = "2026-02-30"
    report,_ = validate_prices(df)
    assert not report.valid
    assert any("Tanggal" in e for e in report.errors)


def test_reject_missing_ihsg_date(tmp_path):
    p,b = generate_demo(tmp_path)
    _, prices = validate_prices(pd.read_csv(p))
    ix = pd.read_csv(b).iloc[1:].copy()
    _, index = validate_index(ix)
    errs,_ = validate_pair(prices, index)
    assert any("IHSG tidak ada" in e for e in errs)
