"""
Order placement and response formatting logic.

This module sits between the CLI and the raw REST client.
It validates inputs, calls the client, formats the response,
and returns a structured result dict the CLI can print.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Optional

from .client import BinanceFuturesClient, BinanceAPIError
from .validators import validate_order_params
from .logging_config import get_logger

logger = get_logger("orders")


# ── Response formatting ───────────────────────────────────────────────────────

def _format_response(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Extract the fields we care about from the raw API response."""
    return {
        "orderId":     raw.get("orderId"),
        "symbol":      raw.get("symbol"),
        "side":        raw.get("side"),
        "type":        raw.get("type"),
        "origQty":     raw.get("origQty"),
        "executedQty": raw.get("executedQty"),
        "avgPrice":    raw.get("avgPrice"),
        "price":       raw.get("price"),
        "stopPrice":   raw.get("stopPrice"),
        "status":      raw.get("status"),
        "timeInForce": raw.get("timeInForce"),
        "updateTime":  raw.get("updateTime"),
    }


# ── Public order functions ────────────────────────────────────────────────────

def place_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str | float,
) -> Dict[str, Any]:
    """
    Place a MARKET order.

    Returns a dict with keys: success, summary, order, raw_response, error.
    """
    return _place(
        client=client,
        symbol=symbol,
        side=side,
        order_type="MARKET",
        quantity=quantity,
    )


def place_limit_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str | float,
    price: str | float,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """
    Place a LIMIT order.

    Returns a dict with keys: success, summary, order, raw_response, error.
    """
    return _place(
        client=client,
        symbol=symbol,
        side=side,
        order_type="LIMIT",
        quantity=quantity,
        price=price,
        time_in_force=time_in_force,
    )


def place_stop_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str | float,
    stop_price: str | float,
) -> Dict[str, Any]:
    """
    Place a STOP_MARKET order (bonus order type).

    Returns a dict with keys: success, summary, order, raw_response, error.
    """
    return _place(
        client=client,
        symbol=symbol,
        side=side,
        order_type="STOP_MARKET",
        quantity=quantity,
        stop_price=stop_price,
    )


# ── Internal dispatcher ───────────────────────────────────────────────────────

def _place(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: Optional[str | float] = None,
    stop_price: Optional[str | float] = None,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """Validate, place, and return a structured result."""

    # ── Validation ────────────────────────────────────────────────────────────
    try:
        validated = validate_order_params(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValueError as exc:
        logger.error("Validation failed: %s", exc)
        return {"success": False, "error": str(exc), "summary": _build_summary(
            symbol, side, order_type, quantity, price, stop_price
        )}

    v_symbol:     str           = validated["symbol"]
    v_side:       str           = validated["side"]
    v_type:       str           = validated["order_type"]
    v_qty:        Decimal       = validated["quantity"]
    v_price:      Optional[Decimal] = validated["price"]
    v_stop_price: Optional[Decimal] = validated["stop_price"]

    summary = _build_summary(v_symbol, v_side, v_type, str(v_qty), v_price, v_stop_price)

    # ── API call ──────────────────────────────────────────────────────────────
    try:
        raw = client.place_order(
            symbol=v_symbol,
            side=v_side,
            order_type=v_type,
            quantity=str(v_qty),
            price=str(v_price) if v_price else None,
            stop_price=str(v_stop_price) if v_stop_price else None,
            time_in_force=time_in_force,
        )
    except BinanceAPIError as exc:
        logger.error("API error placing order: %s", exc)
        return {"success": False, "error": str(exc), "summary": summary}
    except Exception as exc:
        logger.error("Unexpected error placing order: %s", exc, exc_info=True)
        return {"success": False, "error": f"Unexpected error: {exc}", "summary": summary}

    formatted = _format_response(raw)
    logger.info("Order result: %s", formatted)

    return {
        "success": True,
        "summary": summary,
        "order": formatted,
        "raw_response": raw,
        "error": None,
    }


def _build_summary(
    symbol: Any,
    side: Any,
    order_type: Any,
    quantity: Any,
    price: Any,
    stop_price: Any,
) -> Dict[str, Any]:
    return {
        "symbol":     symbol,
        "side":       side,
        "order_type": order_type,
        "quantity":   quantity,
        "price":      price,
        "stop_price": stop_price,
    }
