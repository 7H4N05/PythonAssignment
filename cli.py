"""
CLI entry point for the Binance Futures Testnet trading bot.

Run from the trading_bot/ directory:
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
  python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 60000
  python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 58000
  python cli.py balance
  python cli.py orders --symbol BTCUSDT
  python cli.py cancel --symbol BTCUSDT --order-id 123456789
"""

from __future__ import annotations

import argparse
import io
import os
import sys

# ── Windows console UTF-8 fix ─────────────────────────────────────────────────
# Reconfigure stdout/stderr to UTF-8 so box-drawing characters render correctly
# on Windows terminals (avoids cp1252 UnicodeEncodeError).
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# ── Path bootstrap ─────────────────────────────────────────────────────────────
# Ensure bot/ subdirectory (and this file's parent) are importable regardless
# of where Python is invoked from.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

# Also add parent so `trading_bot` package name works from outside
_PARENT_DIR = os.path.dirname(_THIS_DIR)
if _PARENT_DIR not in sys.path:
    sys.path.insert(0, _PARENT_DIR)

from dotenv import load_dotenv  # noqa: E402

# Try both absolute and relative import styles
try:
    from bot.client import BinanceFuturesClient, BinanceAPIError, NetworkError
    from bot.logging_config import setup_logging
    from bot.orders import place_order, show_account_balances, show_open_orders
except ImportError:
    from trading_bot.bot.client import BinanceFuturesClient, BinanceAPIError, NetworkError  # type: ignore
    from trading_bot.bot.logging_config import setup_logging  # type: ignore
    from trading_bot.bot.orders import place_order, show_account_balances, show_open_orders  # type: ignore

# ── Bootstrap ─────────────────────────────────────────────────────────────────

load_dotenv()  # Load .env if present (searches current dir then parents)
logger = setup_logging()

BANNER = """
  +======================================================+
  |        Binance Futures Testnet  Trading Bot          |
  |              USDT-M  |  Python 3.x                  |
  +======================================================+
"""


# ── Parser construction ───────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet trading bot — place orders via CLI.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Market Buy:
    python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

  Limit Sell:
    python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 2500

  Stop-Market Buy (Bonus):
    python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 70000

  Account balances:
    python cli.py balance

  Open orders:
    python cli.py orders --symbol BTCUSDT

  Cancel order:
    python cli.py cancel --symbol BTCUSDT --order-id 987654321

  Dry run (no order sent):
    python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --dry-run
        """,
    )

    # ── Global options ────────────────────────────────────────────────────────
    parser.add_argument(
        "--api-key",
        default=None,
        help="Binance API key (or set BINANCE_API_KEY env var / .env file).",
    )
    parser.add_argument(
        "--api-secret",
        default=None,
        help="Binance API secret (or set BINANCE_API_SECRET env var / .env file).",
    )
    parser.add_argument(
        "--log-dir",
        default="logs",
        help="Directory to write log files to (default: logs/).",
    )

    subparsers = parser.add_subparsers(dest="command", metavar="<command>")
    subparsers.required = True

    # ── place ─────────────────────────────────────────────────────────────────
    place_parser = subparsers.add_parser(
        "place",
        help="Place a new futures order.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    place_parser.add_argument(
        "--symbol", required=True, help="Trading pair, e.g. BTCUSDT."
    )
    place_parser.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL"],
        type=str.upper,
        help="Order side: BUY or SELL.",
    )
    place_parser.add_argument(
        "--type",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT", "STOP_MARKET", "STOP"],
        type=str.upper,
        help="Order type.",
    )
    place_parser.add_argument(
        "--quantity", required=True, type=float, help="Order quantity (e.g. 0.01)."
    )
    place_parser.add_argument(
        "--price",
        type=float,
        default=None,
        help="Limit price — required for LIMIT and STOP orders.",
    )
    place_parser.add_argument(
        "--stop-price",
        type=float,
        default=None,
        dest="stop_price",
        help="Trigger price — required for STOP_MARKET and STOP orders.",
    )
    place_parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Print request summary without sending to exchange.",
    )

    # ── balance ───────────────────────────────────────────────────────────────
    subparsers.add_parser("balance", help="Show account balances.")

    # ── orders ────────────────────────────────────────────────────────────────
    orders_parser = subparsers.add_parser("orders", help="List open orders.")
    orders_parser.add_argument(
        "--symbol", default=None, help="Filter by symbol (optional)."
    )

    # ── cancel ────────────────────────────────────────────────────────────────
    cancel_parser = subparsers.add_parser("cancel", help="Cancel an open order.")
    cancel_parser.add_argument("--symbol", required=True, help="Trading pair.")
    cancel_parser.add_argument(
        "--order-id", required=True, type=int, dest="order_id", help="Order ID to cancel."
    )

    return parser


# ── Client factory ─────────────────────────────────────────────────────────────

def make_client(args: argparse.Namespace) -> BinanceFuturesClient:
    """Resolve API credentials (CLI > env > .env) and build the client."""
    api_key = args.api_key or os.getenv("BINANCE_API_KEY", "")
    api_secret = args.api_secret or os.getenv("BINANCE_API_SECRET", "")

    if not api_key or not api_secret:
        print(
            "\n  [ERROR] API credentials not found.\n"
            "  Set BINANCE_API_KEY and BINANCE_API_SECRET in your .env file\n"
            "  or pass --api-key / --api-secret flags.\n"
        )
        sys.exit(1)

    return BinanceFuturesClient(api_key=api_key, api_secret=api_secret)


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print(BANNER)

    # --- Pass 1: extract global flags (--api-key etc.) from anywhere in argv ---
    global_parser = argparse.ArgumentParser(add_help=False)
    global_parser.add_argument("--api-key", default=None, dest="api_key")
    global_parser.add_argument("--api-secret", default=None, dest="api_secret")
    global_parser.add_argument("--log-dir", default="logs", dest="log_dir")
    global_args, remaining = global_parser.parse_known_args()

    # Re-init logging now that we know the log-dir
    setup_logging(log_dir=global_args.log_dir)

    # --- Pass 2: parse subcommand from remaining tokens ---
    parser = build_parser()
    args = parser.parse_args(remaining)

    # Merge global credentials onto the subcommand namespace
    args.api_key = global_args.api_key
    args.api_secret = global_args.api_secret
    args.log_dir = global_args.log_dir

    client = make_client(args)

    if args.command == "place":
        result = place_order(
            client=client,
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
            dry_run=args.dry_run,
        )
        sys.exit(0 if result or args.dry_run else 1)

    elif args.command == "balance":
        show_account_balances(client)

    elif args.command == "orders":
        show_open_orders(client, symbol=getattr(args, "symbol", None))

    elif args.command == "cancel":
        try:
            resp = client.cancel_order(symbol=args.symbol, order_id=args.order_id)
            print(f"\n  [OK] Order {args.order_id} cancelled -- status: {resp.get('status')}\n")
        except (BinanceAPIError, NetworkError) as exc:
            print(f"\n  [FAILED] Cancel failed: {exc}\n")
            sys.exit(1)


if __name__ == "__main__":
    main()
