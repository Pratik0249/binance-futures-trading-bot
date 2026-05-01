"""
Input validation for CLI arguments before they reach the API layer.
All validators raise ValueError with a human-readable message on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}   # extendable


# ── Individual field validators ───────────────────────────────────────────────

def validate_symbol(symbol: str) -> str:
    """Normalise and validate a trading symbol (e.g. BTCUSDT)."""
    symbol = symbol.strip().upper()
    if not symbol.isalpha() or len(symbol) < 4:
        raise ValueError(
            f"Invalid symbol '{symbol}'. Expected an alphabetic pair such as BTCUSDT."
        )
    return symbol


def validate_side(side: str) -> str:
    """Validate order side; returns uppercased value."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Validate order type; returns uppercased value."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(quantity: str | float) -> Decimal:
    """Validate and return quantity as a Decimal (must be > 0)."""
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Invalid quantity '{quantity}'. Must be a positive number.")
    if qty <= 0:
        raise ValueError(f"Quantity must be greater than zero, got {quantity}.")
    return qty


def validate_price(price: Optional[str | float]) -> Optional[Decimal]:
    """Validate and return price as a Decimal, or None if not provided."""
    if price is None:
        return None
    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Invalid price '{price}'. Must be a positive number.")
    if p <= 0:
        raise ValueError(f"Price must be greater than zero, got {price}.")
    return p


def validate_stop_price(stop_price: Optional[str | float]) -> Optional[Decimal]:
    """Validate and return stop price as Decimal (used for STOP_MARKET orders)."""
    if stop_price is None:
        return None
    try:
        sp = Decimal(str(stop_price))
    except InvalidOperation:
        raise ValueError(f"Invalid stop price '{stop_price}'. Must be a positive number.")
    if sp <= 0:
        raise ValueError(f"Stop price must be greater than zero, got {stop_price}.")
    return sp


# ── Composite validator ───────────────────────────────────────────────────────

def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: Optional[str | float] = None,
    stop_price: Optional[str | float] = None,
) -> dict:
    """
    Run all field validations and enforce cross-field rules.

    Returns a dict of validated (and normalised) values.
    Raises ValueError with a descriptive message on the first problem found.
    """
    validated = {
        "symbol": validate_symbol(symbol),
        "side": validate_side(side),
        "order_type": validate_order_type(order_type),
        "quantity": validate_quantity(quantity),
        "price": validate_price(price),
        "stop_price": validate_stop_price(stop_price),
    }

    # Cross-field rules
    if validated["order_type"] == "LIMIT" and validated["price"] is None:
        raise ValueError("A price is required for LIMIT orders.")

    if validated["order_type"] == "MARKET" and validated["price"] is not None:
        raise ValueError("Price must not be supplied for MARKET orders.")

    if validated["order_type"] == "STOP_MARKET" and validated["stop_price"] is None:
        raise ValueError("A stop price is required for STOP_MARKET orders.")

    return validated
