"""Data contracts for a single-price-basis, end-of-day prototype."""
PRICE_COLUMNS = [
    "ticker", "trade_date", "open", "high", "low", "close",
    "volume_shares", "trading_value_idr", "price_basis",
    "source_id", "is_synthetic",
]
INDEX_COLUMNS = ["index_code", "trade_date", "close", "source_id", "is_synthetic"]
PRICE_NUMERIC = ["open", "high", "low", "close", "volume_shares", "trading_value_idr"]
INDEX_NUMERIC = ["close"]

# Raw exchange prices only for Step 1; adjustments are developed in Step 2.
ALLOWED_PRICE_BASIS = {"RAW"}
