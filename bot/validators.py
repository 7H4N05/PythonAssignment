"""
Input validation for trading bot CLI parameters.
All validation logic is centralised here so it can be reused across CLIs.
"""

from __future__ import annotations

from typing import Optional

from .logging_config import get_logger

logger = get_logger("validators")

# ── Constants ────────────────────────────────────────────────────────────────

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET", "STOP"}

# Minimum notional / quantity constraints (conservative testnet defaults)
MIN_QUANTITY = 0.001
MAX_QUANTITY = 1_000_000
MIN_PRICE = 0.01
MAX_PRICE = 10_000_000


# ── Exceptions ───────────────────────────────────────────────────────────────

class ValidationError(ValueError):
    """Raised when user-supplied parameters fail validation."""


# ── Validators ───────────────────────────────────────────────────────────────

def validate_symbol(symbol: str) -> str:
    """
    Validate and normalise the trading symbol.

    Args:
        symbol: Raw symbol string from CLI (e.g. 'btcusdt').

    Returns:
        Upper-cased symbol string.

    Raises:
        ValidationError: If the symbol is empty or contains invalid characters.
    """
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValidationError("Symbol must not be empty.")
    if not symbol.isalnum():
        raise ValidationError(
            f"Symbol '{symbol}' contains invalid characters. Use only letters and digits (e.g. BTCUSDT)."
        )
    logger.debug("Symbol validated: %s", symbol)
    return symbol


def validate_side(side: str) -> str:
    """
    Validate the order side.

    Args:
        side: 'BUY' or 'SELL' (case-insensitive).

    Returns:
        Upper-cased side string.

    Raises:
        ValidationError: If side is not BUY or SELL.
    """
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValidationError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    logger.debug("Side validated: %s", side)
    return side


def validate_order_type(order_type: str) -> str:
    """
    Validate the order type.

    Args:
        order_type: e.g. 'MARKET' or 'LIMIT' (case-insensitive).

    Returns:
        Upper-cased order type string.

    Raises:
        ValidationError: If order_type is not in VALID_ORDER_TYPES.
    """
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Invalid order type '{order_type}'. Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    logger.debug("Order type validated: %s", order_type)
    return order_type


def validate_quantity(quantity: float | str) -> float:
    """
    Validate the order quantity.

    Args:
        quantity: Numeric quantity (or string representation).

    Returns:
        Validated float quantity.

    Raises:
        ValidationError: If quantity is out of range or non-numeric.
    """
    try:
        qty = float(quantity)
    except (ValueError, TypeError):
        raise ValidationError(f"Quantity '{quantity}' is not a valid number.")

    if qty <= 0:
        raise ValidationError("Quantity must be greater than 0.")
    if qty < MIN_QUANTITY:
        raise ValidationError(f"Quantity {qty} is below minimum allowed ({MIN_QUANTITY}).")
    if qty > MAX_QUANTITY:
        raise ValidationError(f"Quantity {qty} exceeds maximum allowed ({MAX_QUANTITY}).")

    logger.debug("Quantity validated: %s", qty)
    return qty


def validate_price(price: float | str) -> float:
    """
    Validate the limit price.

    Args:
        price: Numeric price (or string representation).

    Returns:
        Validated float price.

    Raises:
        ValidationError: If price is out of range or non-numeric.
    """
    try:
        prc = float(price)
    except (ValueError, TypeError):
        raise ValidationError(f"Price '{price}' is not a valid number.")

    if prc <= 0:
        raise ValidationError("Price must be greater than 0.")
    if prc < MIN_PRICE:
        raise ValidationError(f"Price {prc} is below minimum allowed ({MIN_PRICE}).")
    if prc > MAX_PRICE:
        raise ValidationError(f"Price {prc} exceeds maximum allowed ({MAX_PRICE}).")

    logger.debug("Price validated: %s", prc)
    return prc


def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float | str,
    price: Optional[float | str] = None,
    stop_price: Optional[float | str] = None,
) -> dict:
    """
    Run all validations and return a clean params dict.

    Args:
        symbol: Trading pair symbol.
        side: BUY or SELL.
        order_type: MARKET, LIMIT, STOP_MARKET, or STOP.
        quantity: Order quantity.
        price: Limit price (required for LIMIT and STOP).
        stop_price: Trigger price (required for STOP_MARKET and STOP).

    Returns:
        Dictionary with validated and normalised parameters.

    Raises:
        ValidationError: If any parameter fails validation.
    """
    validated: dict = {}

    validated["symbol"] = validate_symbol(symbol)
    validated["side"] = validate_side(side)
    validated["type"] = validate_order_type(order_type)
    validated["quantity"] = validate_quantity(quantity)

    order_type_upper = validated["type"]

    # Price required for LIMIT and STOP orders
    if order_type_upper in {"LIMIT", "STOP"}:
        if price is None:
            raise ValidationError(
                f"Price is required for {order_type_upper} orders."
            )
        validated["price"] = validate_price(price)

    # Stop price required for STOP_MARKET and STOP orders
    if order_type_upper in {"STOP_MARKET", "STOP"}:
        if stop_price is None:
            raise ValidationError(
                f"Stop price (--stop-price) is required for {order_type_upper} orders."
            )
        validated["stop_price"] = validate_price(stop_price)

    logger.info(
        "Validation passed — symbol=%s side=%s type=%s qty=%s",
        validated["symbol"],
        validated["side"],
        validated["type"],
        validated["quantity"],
    )
    return validated
