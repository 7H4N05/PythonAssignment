"""
Order placement logic layer.

Sits between the CLI (cli.py) and the raw Binance client (client.py).
Responsible for constructing order payloads, printing human-readable
summaries, and surfacing structured results.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from .client import BinanceFuturesClient, BinanceAPIError, NetworkError
from .logging_config import get_logger
from .validators import ValidationError, validate_order_params

logger = get_logger("orders")

# ── Formatters ───────────────────────────────────────────────────────────────

_SEPARATOR = "-" * 60


def _print_request_summary(params: dict) -> None:
    """Pretty-print the order request before sending."""
    print(f"\n{_SEPARATOR}")
    print("  ORDER REQUEST SUMMARY")
    print(_SEPARATOR)
    print(f"  Symbol     : {params.get('symbol')}")
    print(f"  Side       : {params.get('side')}")
    print(f"  Type       : {params.get('type')}")
    print(f"  Quantity   : {params.get('quantity')}")
    if params.get("price"):
        print(f"  Price      : {params.get('price')}")
    if params.get("stop_price"):
        print(f"  Stop Price : {params.get('stop_price')}")
    print(_SEPARATOR)


def _print_order_response(response: dict) -> None:
    """Pretty-print the Binance order response."""
    print(f"\n{_SEPARATOR}")
    print("  ORDER RESPONSE DETAILS")
    print(_SEPARATOR)
    print(f"  Order ID   : {response.get('orderId')}")
    print(f"  Symbol     : {response.get('symbol')}")
    print(f"  Side       : {response.get('side')}")
    print(f"  Type       : {response.get('type')}")
    print(f"  Status     : {response.get('status')}")
    print(f"  Qty        : {response.get('origQty')}")
    print(f"  Exec Qty   : {response.get('executedQty')}")
    avg_price = response.get("avgPrice") or response.get("price")
    if avg_price:
        print(f"  Avg Price  : {avg_price}")
    print(f"  Time InF.  : {response.get('timeInForce', 'N/A')}")
    print(f"  Client ID  : {response.get('clientOrderId', 'N/A')}")
    print(_SEPARATOR)


def _print_success(order_id: int) -> None:
    print(f"\n  [OK] Order placed successfully  (orderId: {order_id})\n")


def _print_failure(reason: str) -> None:
    print(f"\n  [FAILED] Order failed: {reason}\n")


# ── Order placement ───────────────────────────────────────────────────────────

def place_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: float | str,
    price: Optional[float | str] = None,
    stop_price: Optional[float | str] = None,
    dry_run: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Validate parameters, log the request, place the order, and return the response.

    Args:
        client: Authenticated BinanceFuturesClient instance.
        symbol: Trading pair (e.g. 'BTCUSDT').
        side: 'BUY' or 'SELL'.
        order_type: 'MARKET', 'LIMIT', 'STOP_MARKET', or 'STOP'.
        quantity: Order size.
        price: Limit / stop price (required for LIMIT and STOP).
        stop_price: Trigger price for STOP_MARKET / STOP orders.
        dry_run: If True, print the request summary but do NOT send to API.

    Returns:
        Binance order response dict on success, None on failure.
    """
    # --- 1. Validate ---
    try:
        validated = validate_order_params(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValidationError as exc:
        logger.error("Validation failed: %s", exc)
        _print_failure(str(exc))
        return None

    # --- 2. Print request summary ---
    _print_request_summary(validated)

    if dry_run:
        print("  [DRY RUN] Request not sent to exchange.\n")
        logger.info("Dry-run mode — order not submitted.")
        return None

    # --- 3. Place order ---
    try:
        logger.info(
            "Submitting %s %s order for %s @ %s",
            validated["side"],
            validated["type"],
            validated["symbol"],
            validated.get("price", "MARKET"),
        )
        response = client.place_order(**validated)
    except BinanceAPIError as exc:
        logger.error("Binance API error: code=%s msg=%s", exc.code, exc.msg)
        _print_failure(str(exc))
        return None
    except NetworkError as exc:
        logger.error("Network error: %s", exc)
        _print_failure(str(exc))
        return None
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected error placing order: %s", exc)
        _print_failure(f"Unexpected error: {exc}")
        return None

    # --- 4. Print response & return ---
    _print_order_response(response)
    _print_success(response.get("orderId", "?"))
    logger.info(
        "Order accepted — orderId=%s status=%s execQty=%s",
        response.get("orderId"),
        response.get("status"),
        response.get("executedQty"),
    )
    logger.debug("Full response: %s", json.dumps(response, indent=2))
    return response


# ── Account info ─────────────────────────────────────────────────────────────

def show_account_balances(client: BinanceFuturesClient) -> None:
    """Fetch and print USDT account balance."""
    try:
        info = client.get_account_info()
        print(f"\n{_SEPARATOR}")
        print("  ACCOUNT BALANCES (non-zero)")
        print(_SEPARATOR)
        for asset in info.get("assets", []):
            balance = float(asset.get("walletBalance", 0))
            if balance > 0:
                print(f"  {asset['asset']:10s} : {balance:.4f}")
        print(_SEPARATOR + "\n")
        logger.info("Account balances printed successfully.")
    except (BinanceAPIError, NetworkError) as exc:
        logger.error("Failed to fetch account info: %s", exc)
        print(f"  [WARNING] Could not fetch account info: {exc}")


# ── Open orders ───────────────────────────────────────────────────────────────

def show_open_orders(client: BinanceFuturesClient, symbol: Optional[str] = None) -> None:
    """Fetch and print all open orders."""
    try:
        orders = client.get_open_orders(symbol=symbol)
        print(f"\n{_SEPARATOR}")
        title = f"OPEN ORDERS -- {symbol or 'ALL SYMBOLS'}"
        print(f"  {title}")
        print(_SEPARATOR)
        if not orders:
            print("  No open orders found.")
        else:
            for o in orders:
                print(
                    f"  [{o['orderId']}] {o['symbol']} {o['side']} {o['type']} "
                    f"qty={o['origQty']} price={o.get('price', 'N/A')} status={o['status']}"
                )
        print(_SEPARATOR + "\n")
        logger.info("Open orders displayed — count=%d", len(orders))
    except (BinanceAPIError, NetworkError) as exc:
        logger.error("Failed to fetch open orders: %s", exc)
        print(f"  [WARNING] Could not fetch open orders: {exc}")
