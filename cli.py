"""CLI entrypoint: python -m idxscreener.cli --help"""
import argparse
import json
from pathlib import Path
import sys
import pandas as pd
from .validation import validate_prices, validate_index, validate_pair
from .demo_data import generate_demo
from .storage import connect, ingest, get_summary


def load_and_check(price_path, index_path):
    p = pd.read_csv(price_path)
    b = pd.read_csv(index_path)
    rp, p = validate_prices(p)
    rb, b = validate_index(b)
    pair_errors, pair_warnings = validate_pair(p, b)
    output = {"prices": rp.as_dict(), "benchmark": rb.as_dict(),
              "cross_checks": {"errors": pair_errors, "warnings": pair_warnings}}
    return output, (rp.valid and rb.valid and not pair_errors), p, b


def main(argv=None):
    parser = argparse.ArgumentParser(description="IDX Swing Screener — Step 1")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("generate-demo", help="Buat data sintetis")
    demo.add_argument("--out", default="data/demo")
    for cmd in ("validate", "ingest"):
        sp = commands.add_parser(cmd)
        sp.add_argument("--prices", required=True, help="CSV OHLCV")
        sp.add_argument("--index", required=True, help="CSV IHSG")
        if cmd == "ingest":
            sp.add_argument("--database", default="data/market.duckdb")
            sp.add_argument("--engine", choices=["auto", "duckdb", "sqlite"], default="auto")
    summary = commands.add_parser("summary")
    summary.add_argument("--database", default="data/market.duckdb")
    summary.add_argument("--engine", choices=["auto", "duckdb", "sqlite"], default="auto")
    args = parser.parse_args(argv)

    try:
        if args.command == "generate-demo":
            a,b = generate_demo(args.out)
            print(f"SYNTHETIC ONLY: {a} | {b}")
            return 0
        if args.command in {"validate", "ingest"}:
            result, valid, p, b = load_and_check(args.prices, args.index)
            print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
            if not valid:
                print("VALIDATION FAILED — data tidak disimpan", file=sys.stderr)
                return 1
            if args.command == "validate":
                print("VALIDATION PASSED")
                return 0
            conn, engine = connect(args.database, args.engine)
            try:
                ingest(conn, p, b)
                print(f"INGEST OK ({engine}): {json.dumps(get_summary(conn), ensure_ascii=False)}")
            finally:
                conn.close()
            return 0
        conn, engine = connect(args.database, args.engine)
        try:
            print(json.dumps({"engine": engine, **get_summary(conn)}, indent=2, ensure_ascii=False))
        finally:
            conn.close()
        return 0
    except (ValueError, FileNotFoundError, KeyError, RuntimeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
