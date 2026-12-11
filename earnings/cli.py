"""Command line for the UPX earnings optimizer."""

from __future__ import annotations

import argparse
import sys

from earnings.optimize import recommend
from earnings.portfolio import DEFAULT_RATE, load_account, load_file
from earnings.report import render


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Rank Upland mints and buys that raise passive UPX earnings."
    )
    parser.add_argument(
        "portfolio",
        nargs="?",
        help="Portfolio JSON. Omit this when you pass --account.",
    )
    parser.add_argument("--account", help="Upland appchain account, for example abcdefghijkl.")
    parser.add_argument(
        "--budget",
        type=float,
        help="UPX to spend. Defaults to the file's upx field or the on-chain balance.",
    )
    parser.add_argument(
        "--rate",
        type=float,
        default=None,
        help="Season yield rate. 0.147 is any 5 missions. 0.152 is every mission.",
    )
    parser.add_argument(
        "--candidate",
        action="append",
        type=int,
        default=[],
        help="Property id to price. Repeat for each mint or listing. Used with --account.",
    )
    parser.add_argument(
        "--max-properties",
        type=int,
        default=100,
        help="Maximum owned properties to read from the chain.",
    )
    args = parser.parse_args(argv)

    if args.account and args.portfolio:
        parser.error("Pass a portfolio file or --account, not both.")
    if not args.account and not args.portfolio:
        parser.error("Pass a portfolio file or --account.")

    if args.account:
        portfolio = load_account(
            args.account,
            budget=args.budget,
            rate=args.rate if args.rate is not None else DEFAULT_RATE,
            candidate_ids=args.candidate,
            max_properties=args.max_properties,
        )
    else:
        portfolio = load_file(args.portfolio, budget=args.budget, rate=args.rate)

    plans = recommend(
        portfolio.owned,
        portfolio.candidates,
        portfolio.collections,
        portfolio.budget,
        portfolio.rate,
        portfolio.buyer_fee,
    )
    sys.stdout.write(render(portfolio, plans))
    return 0
