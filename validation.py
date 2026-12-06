"""Strict data validation without trading-calendar assumptions.

A date on a holiday is not automatically invalid: history must be compared to
an authoritative exchange calendar, which is not bundled in this demo.
"""
from dataclasses import dataclass, field
import pandas as pd
from .schema import PRICE_COLUMNS, INDEX_COLUMNS, PRICE_NUMERIC, ALLOWED_PRICE_BASIS

@dataclass
class ValidationReport:
    kind: str
    row_count: int
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.errors

    def as_dict(self):
        return {"kind": self.kind, "rows": self.row_count,
                "valid": self.valid, "errors": self.errors, "warnings": self.warnings}


def _parse_common(df, expected, report):
    missing = [c for c in expected if c not in df.columns]
    if missing:
        report.errors.append("Kolom wajib hilang: " + ", ".join(missing))
        return None
    out = df[expected].copy()
    if out.empty:
        report.errors.append("Dataset kosong")
        return out
    # Disallow silently converting bad rows to valid rows.
    d = pd.to_datetime(out["trade_date"], format="%Y-%m-%d", errors="coerce")
    if d.isna().any():
        report.errors.append(f"Tanggal tidak valid (YYYY-MM-DD): {int(d.isna().sum())} baris")
    out["trade_date"] = d
    if out["source_id"].isna().any() or out["source_id"].astype(str).str.strip().eq("").any():
        report.errors.append("source_id harus terisi")
    raw_flag = out["is_synthetic"].astype(str).str.strip().str.lower()
    if not raw_flag.isin(["true", "false", "1", "0"]).all():
        report.errors.append("is_synthetic hanya boleh true/false atau 1/0")
    out["is_synthetic"] = raw_flag.map({"true": True, "false": False, "1": True, "0": False})
    if out["is_synthetic"].nunique(dropna=True) > 1:
        report.errors.append("Dataset tidak boleh mencampurkan data sintetis dan asli")
    return out


def validate_prices(df):
    report = ValidationReport("daily_prices", len(df))
    x = _parse_common(df, PRICE_COLUMNS, report)
    if x is None or x.empty:
        return report, x
    x["ticker"] = x["ticker"].astype("string").str.strip().str.upper()
    if x["ticker"].isna().any() or x["ticker"].eq("").any():
        report.errors.append("Ticker tidak boleh kosong")
    x["price_basis"] = x["price_basis"].astype(str).str.strip().str.upper()
    if not x["price_basis"].isin(ALLOWED_PRICE_BASIS).all():
        report.errors.append("Step 1 hanya menerima price_basis=RAW; penyesuaian corporate action belum dibuat")
    for col in PRICE_NUMERIC:
        x[col] = pd.to_numeric(x[col], errors="coerce")
        if x[col].isna().any():
            report.errors.append(f"{col}: {int(x[col].isna().sum())} nilai kosong/non-numerik")
    if x["trade_date"].notna().all() and x.duplicated(["ticker", "trade_date"]).any():
        report.errors.append("Duplikat pasangan ticker + trade_date")
    if x[["open", "high", "low", "close"]].le(0).any().any():
        report.errors.append("Harga OHLC harus lebih besar dari nol")
    if x[["volume_shares", "trading_value_idr"]].lt(0).any().any():
        report.errors.append("Volume dan nilai transaksi tidak boleh negatif")
    if (x["volume_shares"].dropna() % 1 != 0).any():
        report.errors.append("volume_shares harus bilangan bulat")
    if (x["high"] < x[["open", "close", "low"]].max(axis=1)).any():
        report.errors.append("High lebih rendah dari Open/Close/Low pada sebagian baris")
    if (x["low"] > x[["open", "close", "high"]].min(axis=1)).any():
        report.errors.append("Low lebih tinggi dari Open/Close/High pada sebagian baris")
    zero = ((x["volume_shares"] == 0) | (x["trading_value_idr"] == 0)).sum()
    if zero:
        report.warnings.append(f"{int(zero)} baris volume/value nol; periksa apakah sesi non-trading")
    if len(x) < 100:
        report.warnings.append("Kurang dari 100 baris; EMA50 memerlukan sejarah panjang dan warm-up")
    # Users may provide only a subset for a recent period; not a validation error.
    return report, x.sort_values(["ticker", "trade_date"]).reset_index(drop=True)


def validate_index(df):
    report = ValidationReport("market_index", len(df))
    x = _parse_common(df, INDEX_COLUMNS, report)
    if x is None or x.empty:
        return report, x
    x["index_code"] = x["index_code"].astype("string").str.strip().str.upper()
    x["close"] = pd.to_numeric(x["close"], errors="coerce")
    if x["index_code"].isna().any() or x["index_code"].eq("").any():
        report.errors.append("index_code tidak boleh kosong")
    if x["close"].isna().any() or x["close"].le(0).any():
        report.errors.append("Index close harus numerik dan positif")
    if x.duplicated(["index_code", "trade_date"]).any():
        report.errors.append("Duplikat pasangan index_code + trade_date")
    if not x["index_code"].eq("IHSG").all():
        report.errors.append("Step 1 hanya menerima index_code=IHSG")
    return report, x.sort_values(["index_code", "trade_date"]).reset_index(drop=True)


def validate_pair(prices, index):
    warnings = []
    errors = []
    if prices is None or index is None or prices.empty or index.empty:
        return ["Harga dan benchmark harus tersedia"], warnings
    if set(prices["is_synthetic"].dropna()) != set(index["is_synthetic"].dropna()):
        errors.append("Harga dan IHSG tidak boleh berbeda status sintetis/asli")
    gaps = sorted(set(prices["trade_date"].dropna()) - set(index["trade_date"].dropna()))
    if gaps:
        errors.append(f"IHSG tidak ada untuk {len(gaps)} tanggal harga. Contoh: {gaps[0].strftime('%Y-%m-%d')}")
    return errors, warnings

