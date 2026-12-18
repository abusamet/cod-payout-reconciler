# SPDX-License-Identifier: MIT
"""Command-line interface.

Exit codes: 0 = payout matched, 2 = exceptions / mismatch found,
1 = usage or input error. That makes the CLI safe to run in CI/cron.

Author: Abu Samet Ibna Haque
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

from .csv_io import load_parcels_file, load_statement_file
from .money import parse_money
from .reconcile import reconcile
from .report import (dispute_message, render_exceptions_csv, render_json,
                     render_text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cod-payout-reconciler",
        description="Reconcile a courier COD payout statement against "
                    "your own parcel list (Bangladesh F-commerce).")
    sub = parser.add_subparsers(dest="command", required=True)
    rec = sub.add_parser("reconcile", help="reconcile two CSV files")
    rec.add_argument("--parcels", required=True,
                     help="your parcel list CSV")
    rec.add_argument("--statement", required=True,
                     help="courier payout statement CSV")
    rec.add_argument("--received", default=None,
                     help="amount that actually arrived (bank/bKash), "
                          "e.g. 5140 or 'Tk 5,140'")
    rec.add_argument("--tolerance", default="0.01",
                     help="ignore differences up to this many taka")
    rec.add_argument("--as-of", default=None,
                     help="date for stale-unpaid check (YYYY-MM-DD)")
    rec.add_argument("--stale-days", type=int, default=7,
                     help="delivered-but-unpaid parcels older than this "
                          "are flagged stale (default 7)")
    rec.add_argument("--lang", choices=("en", "bn"), default="en")
    rec.add_argument("--format", choices=("text", "json"), default="text")
    rec.add_argument("--exceptions-csv", default=None,
                     help="also write exceptions to this CSV path")
    rec.add_argument("--dispute", action="store_true",
                     help="also print a ready-to-send dispute message")
    rec.add_argument("--courier", default="the courier",
                     help="courier name used in the dispute message")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        parcels = load_parcels_file(args.parcels)
        statement = load_statement_file(args.statement)
        received = (parse_money(args.received)
                    if args.received is not None else None)
        as_of = date.fromisoformat(args.as_of) if args.as_of else None
        report = reconcile(
            parcels, statement, received=received,
            tolerance=Decimal(args.tolerance), as_of=as_of,
            stale_days=args.stale_days)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(render_json(report) if args.format == "json"
          else render_text(report, lang=args.lang))
    if args.exceptions_csv:
        Path(args.exceptions_csv).write_text(
            render_exceptions_csv(report), encoding="utf-8")
    if args.dispute:
        print()
        print(dispute_message(report, lang=args.lang, courier=args.courier))
    return 0 if report.verdict == "matched" else 2


if __name__ == "__main__":
    raise SystemExit(main())
