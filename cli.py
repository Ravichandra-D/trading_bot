#!/usr/bin/env python3
"""
cli.py
~~~~~~
Command-line interface for the Binance Futures Testnet trading bot.

Usage examples
--------------
# Market BUY
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Limit SELL
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3500

# Stop-Market BUY
python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 65000

# List open orders
python cli.py open-orders --symbol BTCUSDT

# Account info
python cli.py account
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from bot.client import BinanceClient, BinanceAPIError, NetworkError
from bot.logging_config import setup_logging, get_logger
from bot.orders import place_order

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_RESET = "\033[0m"
_GREEN = "\033[92m"
_RED = "\033[91m"
_CYAN = "\033[96m"
_YELLOW = "\033[93m"
_BOLD = "\033[1m"


def _color(text: str, code: str) -> str:
    """Wrap *text* in ANSI colour codes if stdout is a TTY."""
    if sys.stdout.isatty():
        return f"{code}{text}{_RESET}"
    return text


def _print_separator(char: str = "─", width: int = 60):
    print(_color(char * width, _CYAN))


def _print_kv(key: str, value, indent: int = 2):
    pad = " " * indent
    print(f"{pad}{_color(key + ':', _BOLD)} {value}")


def _print_order_summary(params: dict):
    _print_separator()
    print(_color("  ORDER REQUEST SUMMARY", _BOLD))
    _print_separator()
    for k, v in params.items():
        if v is not None:
            _print_kv(k.capitalize(), v)


def _print_order_response(resp: dict):
    _print_separator()
    print(_color("  ORDER RESPONSE", _BOLD))
    _print_separator()
    for k, v in resp.items():
        if v is not None and v != "":
            _print_kv(k, v)


# ---------------------------------------------------------------------------
# Credential loading
# ---------------------------------------------------------------------------

def _load_credentials() -> tuple[str, str]:
    """
    Load API credentials from environment variables.

    Set them with:
        export BINANCE_API_KEY="your_key"
        export BINANCE_API_SECRET="your_secret"
    """
    api_key = os.environ.get("BINANCE_API_KEY", "").strip()
    api_secret = os.environ.get("BINANCE_API_SECRET", "").strip()

    if not api_key or not api_secret:
        print(
            _color(
                "\n[ERROR] API credentials not found.\n"
                "Set BINANCE_API_KEY and BINANCE_API_SECRET environment variables.\n"
                "Example:\n"
                "  export BINANCE_API_KEY='your_testnet_key'\n"
                "  export BINANCE_API_SECRET='your_testnet_secret'\n",
                _RED,
            )
        )
        sys.exit(1)

    return api_key, api_secret


# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------

def cmd_place(args: argparse.Namespace, client: BinanceClient, logger):
    """Handle the 'place' sub-command."""
    _print_separator("═")
    print(_color("  BINANCE FUTURES TESTNET — PLACE ORDER", _BOLD))
    _print_separator("═")

    result = place_order(
        client=client,
        symbol=args.symbol,
        side=args.side,
        order_type=args.type,
        quantity=args.quantity,
        price=getattr(args, "price", None),
        stop_price=getattr(args, "stop_price", None),
    )

    _print_order_summary(result["params"])

    if result["success"]:
        _print_order_response(result["response"])
        _print_separator()
        print(_color("  ✅  Order placed successfully!", _GREEN))
        _print_separator("═")
    else:
        _print_separator()
        print(_color(f"  ❌  Order failed: {result['error']}", _RED))
        _print_separator("═")
        sys.exit(1)


def cmd_open_orders(args: argparse.Namespace, client: BinanceClient, logger):
    """Handle the 'open-orders' sub-command."""
    symbol = getattr(args, "symbol", None)
    logger.info("Fetching open orders | symbol=%s", symbol or "ALL")

    try:
        orders = client.get_open_orders(symbol=symbol)
    except (BinanceAPIError, NetworkError) as exc:
        print(_color(f"[ERROR] {exc}", _RED))
        sys.exit(1)

    _print_separator("═")
    print(_color(f"  OPEN ORDERS{' for ' + symbol if symbol else ''}", _BOLD))
    _print_separator("═")

    if not orders:
        print("  No open orders found.")
    else:
        for i, order in enumerate(orders, 1):
            print(f"\n  Order #{i}")
            for k in ("orderId", "symbol", "side", "type", "price", "origQty", "status"):
                if order.get(k) is not None:
                    _print_kv(k, order[k])

    _print_separator("═")


def cmd_account(args: argparse.Namespace, client: BinanceClient, logger):
    """Handle the 'account' sub-command – prints a concise summary."""
    logger.info("Fetching account information")

    try:
        info = client.get_account()
    except (BinanceAPIError, NetworkError) as exc:
        print(_color(f"[ERROR] {exc}", _RED))
        sys.exit(1)

    _print_separator("═")
    print(_color("  ACCOUNT SUMMARY", _BOLD))
    _print_separator("═")
    _print_kv("Total Wallet Balance", info.get("totalWalletBalance"))
    _print_kv("Available Balance", info.get("availableBalance"))
    _print_kv("Total Unrealised PnL", info.get("totalUnrealizedProfit"))
    _print_kv("Can Trade", info.get("canTrade"))

    positions = [p for p in info.get("positions", []) if float(p.get("positionAmt", 0)) != 0]
    if positions:
        print()
        print(_color("  Open Positions:", _BOLD))
        for pos in positions:
            print(
                f"    {pos['symbol']}  amt={pos['positionAmt']}  "
                f"unrealisedPnL={pos['unrealizedProfit']}"
            )

    _print_separator("═")


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet trading bot – place MARKET, LIMIT, and STOP_MARKET orders.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity (default: INFO)",
    )

    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    # -- place ---------------------------------------------------------------
    p_place = sub.add_parser("place", help="Place a new futures order")
    p_place.add_argument("--symbol", required=True, help="Trading symbol, e.g. BTCUSDT")
    p_place.add_argument(
        "--side", required=True, choices=["BUY", "SELL"], help="Order side"
    )
    p_place.add_argument(
        "--type",
        required=True,
        choices=["MARKET", "LIMIT", "STOP_MARKET"],
        dest="type",
        help="Order type",
    )
    p_place.add_argument("--quantity", required=True, type=float, help="Order quantity")
    p_place.add_argument(
        "--price",
        type=float,
        default=None,
        help="Limit price (required for LIMIT orders)",
    )
    p_place.add_argument(
        "--stop-price",
        type=float,
        default=None,
        dest="stop_price",
        help="Stop trigger price (required for STOP_MARKET orders)",
    )

    # -- open-orders ---------------------------------------------------------
    p_open = sub.add_parser("open-orders", help="List open orders")
    p_open.add_argument("--symbol", default=None, help="Filter by symbol (optional)")

    # -- account -------------------------------------------------------------
    sub.add_parser("account", help="Show account summary")

    return parser


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    parser = build_parser()
    args = parser.parse_args()

    logger = setup_logging(args.log_level)
    log = get_logger("cli")
    log.info("Trading bot started | command=%s", args.command)

    api_key, api_secret = _load_credentials()

    with BinanceClient(api_key=api_key, api_secret=api_secret) as client:
        if args.command == "place":
            cmd_place(args, client, log)
        elif args.command == "open-orders":
            cmd_open_orders(args, client, log)
        elif args.command == "account":
            cmd_account(args, client, log)
        else:
            parser.print_help()

    log.info("Trading bot finished | command=%s", args.command)


if __name__ == "__main__":
    main()
