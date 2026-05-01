#!/usr/bin/env python3
"""
Trading Bot CLI — Binance Futures Testnet (USDT-M)

Usage examples
--------------
# Market BUY
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Limit SELL
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3500

# Stop-Market BUY (bonus order type)
python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 95000

# Account balance
python cli.py account

# Open orders
python cli.py open-orders --symbol BTCUSDT
"""

from __future__ import annotations

import json
import os
import sys
from typing import Optional

import argparse

from bot.client import BinanceFuturesClient, BinanceAPIError
from bot.logging_config import setup_logging, get_logger
from bot import orders as order_service


# ── Helpers ───────────────────────────────────────────────────────────────────

def _env(key: str, flag_value: Optional[str]) -> str:
    """Prefer CLI flag; fall back to environment variable."""
    val = flag_value or os.environ.get(key, "")
    if not val:
        print(f"[ERROR] Missing required value for '{key}'. "
              f"Pass --api-key / --api-secret or set the environment variable.")
        sys.exit(1)
    return val


def _separator(char: str = "─", width: int = 60) -> str:
    return char * width


def _print_summary(summary: dict) -> None:
    print(_separator())
    print("  ORDER REQUEST SUMMARY")
    print(_separator())
    print(f"  Symbol     : {summary.get('symbol')}")
    print(f"  Side       : {summary.get('side')}")
    print(f"  Type       : {summary.get('order_type')}")
    print(f"  Quantity   : {summary.get('quantity')}")
    if summary.get("price"):
        print(f"  Limit Price: {summary.get('price')}")
    if summary.get("stop_price"):
        print(f"  Stop Price : {summary.get('stop_price')}")
    print(_separator())


def _print_order(order: dict) -> None:
    print("  ORDER RESPONSE")
    print(_separator())
    print(f"  Order ID     : {order.get('orderId')}")
    print(f"  Status       : {order.get('status')}")
    print(f"  Executed Qty : {order.get('executedQty')}")
    avg = order.get("avgPrice")
    if avg and float(avg) > 0:
        print(f"  Avg Price    : {avg}")
    if order.get("timeInForce"):
        print(f"  Time-in-Force: {order.get('timeInForce')}")
    print(_separator())


# ── Sub-command: place ────────────────────────────────────────────────────────

def cmd_place(args: argparse.Namespace, client: BinanceFuturesClient) -> None:
    order_type = args.type.upper()

    if order_type == "MARKET":
        result = order_service.place_market_order(
            client=client,
            symbol=args.symbol,
            side=args.side,
            quantity=args.quantity,
        )
    elif order_type == "LIMIT":
        if not args.price:
            print("[ERROR] --price is required for LIMIT orders.")
            sys.exit(1)
        result = order_service.place_limit_order(
            client=client,
            symbol=args.symbol,
            side=args.side,
            quantity=args.quantity,
            price=args.price,
            time_in_force=args.time_in_force,
        )
    elif order_type == "STOP_MARKET":
        if not args.stop_price:
            print("[ERROR] --stop-price is required for STOP_MARKET orders.")
            sys.exit(1)
        result = order_service.place_stop_market_order(
            client=client,
            symbol=args.symbol,
            side=args.side,
            quantity=args.quantity,
            stop_price=args.stop_price,
        )
    else:
        print(f"[ERROR] Unsupported order type: {order_type}")
        sys.exit(1)

    _print_summary(result["summary"])

    if result["success"]:
        _print_order(result["order"])
        print("  ✅  Order placed successfully!")
    else:
        print(f"  ❌  Order FAILED: {result['error']}")
        sys.exit(1)

    if args.json:
        print("\n  Raw JSON response:")
        print(json.dumps(result.get("raw_response", {}), indent=2))


# ── Sub-command: account ──────────────────────────────────────────────────────

def cmd_account(args: argparse.Namespace, client: BinanceFuturesClient) -> None:
    logger = get_logger("cli")
    try:
        data = client.get_account()
    except BinanceAPIError as exc:
        print(f"[ERROR] {exc}")
        sys.exit(1)

    print(_separator())
    print("  ACCOUNT SUMMARY")
    print(_separator())
    print(f"  Total Wallet Balance   : {data.get('totalWalletBalance')} USDT")
    print(f"  Available Balance      : {data.get('availableBalance')} USDT")
    print(f"  Total Unrealised PnL   : {data.get('totalUnrealizedProfit')} USDT")
    print(_separator())

    if args.json:
        print(json.dumps(data, indent=2))


# ── Sub-command: open-orders ──────────────────────────────────────────────────

def cmd_open_orders(args: argparse.Namespace, client: BinanceFuturesClient) -> None:
    try:
        data = client.get_open_orders(symbol=args.symbol)
    except BinanceAPIError as exc:
        print(f"[ERROR] {exc}")
        sys.exit(1)

    print(_separator())
    print(f"  OPEN ORDERS  ({len(data)} found)")
    print(_separator())
    for o in data:
        print(
            f"  [{o.get('orderId')}] {o.get('side')} {o.get('type')} "
            f"{o.get('origQty')} {o.get('symbol')} @ {o.get('price')} "
            f"| status={o.get('status')}"
        )
    if not data:
        print("  No open orders.")
    print(_separator())


# ── Argument parser ───────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    parser.add_argument("--api-key",    metavar="KEY",    help="Binance API key (or set BINANCE_API_KEY env var)")
    parser.add_argument("--api-secret", metavar="SECRET", help="Binance API secret (or set BINANCE_API_SECRET env var)")
    parser.add_argument("--log-level",  default="INFO",   choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                        help="Console log verbosity (default: INFO)")

    sub = parser.add_subparsers(dest="command", required=True)

    # ── place ──────────────────────────────────────────────────────────────
    p_place = sub.add_parser("place", help="Place a new order")
    p_place.add_argument("--symbol",       required=True,  metavar="SYMBOL",  help="Trading pair, e.g. BTCUSDT")
    p_place.add_argument("--side",         required=True,  choices=["BUY", "SELL", "buy", "sell"],
                         metavar="SIDE",   help="BUY or SELL")
    p_place.add_argument("--type",         required=True,  metavar="TYPE",
                         help="Order type: MARKET | LIMIT | STOP_MARKET")
    p_place.add_argument("--quantity",     required=True,  type=float,  metavar="QTY",   help="Order quantity")
    p_place.add_argument("--price",        type=float,     metavar="PRICE",  help="Limit price (LIMIT orders)")
    p_place.add_argument("--stop-price",   type=float,     metavar="STOP",   help="Stop trigger price (STOP_MARKET orders)")
    p_place.add_argument("--time-in-force", default="GTC", choices=["GTC", "IOC", "FOK"],
                         help="Time-in-force for LIMIT orders (default: GTC)")
    p_place.add_argument("--json",         action="store_true", help="Print raw JSON response")

    # ── account ────────────────────────────────────────────────────────────
    p_acc = sub.add_parser("account", help="Show account balance")
    p_acc.add_argument("--json", action="store_true", help="Print raw JSON response")

    # ── open-orders ────────────────────────────────────────────────────────
    p_oo = sub.add_parser("open-orders", help="List open orders")
    p_oo.add_argument("--symbol", metavar="SYMBOL", help="Filter by symbol (optional)")
    p_oo.add_argument("--json",   action="store_true", help="Print raw JSON response")

    return parser


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Initialise logging first so everything below is captured
    setup_logging(args.log_level)
    logger = get_logger("cli")

    api_key    = _env("BINANCE_API_KEY",    args.api_key)
    api_secret = _env("BINANCE_API_SECRET", args.api_secret)

    logger.info("Command: %s", args.command)

    try:
        client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)
    except Exception as exc:
        print(f"[ERROR] Failed to initialise client: {exc}")
        logger.error("Client init failed: %s", exc, exc_info=True)
        sys.exit(1)

    dispatch = {
        "place":       cmd_place,
        "account":     cmd_account,
        "open-orders": cmd_open_orders,
    }
    dispatch[args.command](args, client)


if __name__ == "__main__":
    main()
