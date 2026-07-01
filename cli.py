#!/usr/bin/env python3
"""
cli.py
------
Command-line entry point for the Binance Futures Testnet trading bot.

Examples
--------
Market order (BUY):
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

Limit order (SELL):
    python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 60000

Stop-limit order (bonus, BUY):
    python cli.py --symbol BTCUSDT --side BUY --type STOP_LIMIT --quantity 0.01 \\
        --price 58200 --stop-price 58000

Validate input only, without calling the API:
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --dry-run
"""

import argparse
import os
import sys

from dotenv import load_dotenv

from bot.client import BinanceAPIError, BinanceFuturesClient, BinanceNetworkError
from bot.logging_config import setup_logging
from bot.orders import OrderManager, format_request_summary, format_response_summary
from bot.validators import validate_order_input

DEFAULT_BASE_URL = "https://testnet.binancefuture.com"


def build_parser():
    parser = argparse.ArgumentParser(
        prog="trading-bot",
        description="Place MARKET / LIMIT / STOP_LIMIT orders on Binance Futures Testnet (USDT-M).",
    )
    parser.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
    parser.add_argument(
        "--side", required=True, choices=["BUY", "SELL", "buy", "sell"], help="Order side"
    )
    parser.add_argument(
        "--type",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT", "STOP_LIMIT", "market", "limit", "stop_limit"],
        help="Order type",
    )
    parser.add_argument("--quantity", required=True, help="Order quantity, e.g. 0.01")
    parser.add_argument(
        "--price", help="Limit price. Required for LIMIT and STOP_LIMIT orders."
    )
    parser.add_argument(
        "--stop-price",
        dest="stop_price",
        help="Stop trigger price. Required for STOP_LIMIT orders.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate input and print the order summary without calling the API.",
    )
    return parser


def main(argv=None):
    load_dotenv()
    logger = setup_logging()

    parser = build_parser()
    args = parser.parse_args(argv)

    # ---------------- validation ----------------
    try:
        order = validate_order_input(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
    except ValueError as exc:
        logger.error("Input validation failed: %s", exc)
        print(f"\nInvalid input: {exc}\n")
        return 1

    print("\n" + format_request_summary(order))

    if args.dry_run:
        print("\n[DRY RUN] Input is valid. No API call was made.\n")
        return 0

    # ---------------- credentials ----------------
    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    base_url = os.getenv("BINANCE_BASE_URL", DEFAULT_BASE_URL)

    try:
        client = BinanceFuturesClient(api_key, api_secret, base_url=base_url)
    except ValueError as exc:
        logger.error("Client initialization failed: %s", exc)
        print(f"\nConfiguration error: {exc}\n")
        return 1

    manager = OrderManager(client)

    # ---------------- place order ----------------
    try:
        success, response = manager.place_order(order)
    except (BinanceAPIError, BinanceNetworkError) as exc:
        # Safety net -- place_order() normally catches these itself,
        # this guards against any future refactor that forgets to.
        logger.exception("Unexpected error while placing order")
        print(f"\nUnexpected error: {exc}\n")
        return 1

    print(format_response_summary(success, response))
    print()

    if success:
        print("Order placed successfully. See logs/trading_bot.log for full details.\n")
        return 0
    else:
        print("Order failed. See logs/trading_bot.log for full details.\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
