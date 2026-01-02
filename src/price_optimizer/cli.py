"""
Price Optimizer CLI
===================

Usage:
    price-optimizer analyze 12345678 --months 3
    popt analyze 12345678 --output prices.json
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from .optimizer import PriceOptimizer


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="price-optimizer",
        description="💰 Price Optimizer - Dynamic pricing for Airbnb",
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Analyze command
    analyze = subparsers.add_parser("analyze", help="Analyze pricing")
    analyze.add_argument("listing", help="Airbnb listing ID")
    analyze.add_argument("--months", type=int, default=3, help="Months to analyze")
    analyze.add_argument("--competitors", help="Comma-separated competitor IDs")
    analyze.add_argument("--currency", default="EUR", help="Currency")
    analyze.add_argument("-o", "--output", type=Path, help="Output JSON file")
    analyze.add_argument("-q", "--quiet", action="store_true", help="Suppress output")
    analyze.add_argument("--json", action="store_true", help="JSON output to stdout")
    
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 1.0.0")
    
    return parser


async def run_analyze(args) -> int:
    try:
        competitor_ids = None
        if args.competitors:
            competitor_ids = [c.strip() for c in args.competitors.split(",")]
        
        async with PriceOptimizer(currency=args.currency) as optimizer:
            result = await optimizer.analyze(
                args.listing,
                competitor_ids=competitor_ids,
                months=args.months,
                verbose=not args.quiet and not args.json,
            )
        
        if args.json:
            print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                json.dump(result.to_dict(), f, indent=2, ensure_ascii=False)
            if not args.quiet:
                print(f"\n✅ Report saved to: {args.output}")
        
        return 0
        
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        return 1


def main():
    parser = create_parser()
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 0
    
    if args.command == "analyze":
        return asyncio.run(run_analyze(args))
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
