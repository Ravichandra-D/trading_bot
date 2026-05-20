"""
orders.py
~~~~~~~~~
High-level order placement functions.

Separates business logic (order construction, result formatting)
from the transport layer (client.py) and user interface (cli.py).
"""

from __future__ import annotations

from typing import Any

from .client import BinanceClient, BinanceAPIError, NetworkError
from .logging_config import get_logger
from .validators import validate_all, ValidationError

logger = get_logger("orders")


def _format_order_response(resp: dict) -> dict:
    """Extract the most useful fields from a raw Binance order response."""
    return {
        "orderId": resp.get("orderId"),
        "clientOrderId": resp.get("clientOrderId"),
        "symbol": resp.get("symbol"),
        "side": resp.get("side"),
        "type": resp.get("type"),
        "origQty": resp.get("origQty"),
        "executedQty": resp.get("executedQty"),
        "avgPrice": resp.get("avgPrice"),
        "price": resp.get("price"),
        "stopPrice": resp.get("stopPrice"),
        "status": resp.get("status"),
        "timeInForce": resp.get("timeInForce"),
        "updateTime": resp.get("updateTime"),
    }


def place_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: Any,
    price: Any = None,
    stop_price: Any = None,
) -> dict:
    """
    Validate inputs, place the order, and return a structured result dict.

    Returns
    -------
    {
        "success": bool,
        "params":  dict,   # cleaned, validated input parameters
        "response": dict,  # formatted Binance response (on success)
        "error":   str,    # human-readable error message (on failure)
    }
    """
    # --- Validation ---------------------------------------------------------
    try:
        params = validate_all(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
        )
    except ValidationError as exc:
        logger.warning("Validation failed: %s", exc)
        return {"success": False, "params": {}, "response": {}, "error": str(exc)}

    # Validate stop_price for STOP_MARKET
    if params["order_type"] == "STOP_MARKET":
        sp = stop_price if stop_price is not None else price
        if sp is None:
            msg = "stop_price (--stop-price) is required for STOP_MARKET orders."
            logger.warning(msg)
            return {"success": False, "params": params, "response": {}, "error": msg}
        try:
            params["stop_price"] = float(sp)
        except (TypeError, ValueError):
            msg = f"stop_price '{sp}' is not a valid number."
            return {"success": False, "params": params, "response": {}, "error": msg}

    logger.info(
        "Order parameters validated | symbol=%s side=%s type=%s qty=%s price=%s",
        params["symbol"],
        params["side"],
        params["order_type"],
        params["quantity"],
        params.get("price"),
    )

    # --- API call -----------------------------------------------------------
    try:
        raw = client.new_order(
            symbol=params["symbol"],
            side=params["side"],
            order_type=params["order_type"],
            quantity=params["quantity"],
            price=params.get("price"),
            stop_price=params.get("stop_price"),
        )
    except ValidationError as exc:
        logger.error("Unexpected validation error during API call: %s", exc)
        return {"success": False, "params": params, "response": {}, "error": str(exc)}
    except BinanceAPIError as exc:
        logger.error("Binance API error: code=%s msg=%s", exc.code, exc.message)
        return {"success": False, "params": params, "response": {}, "error": str(exc)}
    except NetworkError as exc:
        logger.error("Network error while placing order: %s", exc)
        return {"success": False, "params": params, "response": {}, "error": str(exc)}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected error while placing order: %s", exc)
        return {"success": False, "params": params, "response": {}, "error": f"Unexpected error: {exc}"}

    formatted = _format_order_response(raw)
    logger.info(
        "Order placed successfully | orderId=%s status=%s executedQty=%s avgPrice=%s",
        formatted.get("orderId"),
        formatted.get("status"),
        formatted.get("executedQty"),
        formatted.get("avgPrice"),
    )

    return {"success": True, "params": params, "response": formatted, "error": ""}
