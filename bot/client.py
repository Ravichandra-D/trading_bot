"""
client.py
~~~~~~~~~
Low-level Binance Futures Testnet REST client.

Handles:
  - HMAC-SHA256 request signing
  - Timestamp synchronisation
  - HTTP session reuse
  - Structured request/response logging
  - Specific exception types for different failure modes
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any
from urllib.parse import urlencode

import requests

from .logging_config import get_logger

logger = get_logger("client")

BASE_URL = "https://testnet.binancefuture.com"
_RECV_WINDOW = 5000  # ms


class BinanceAPIError(Exception):
    """Raised when Binance returns a non-2xx response or an error payload."""

    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message}")


class NetworkError(Exception):
    """Raised on connection/timeout failures."""


class BinanceClient:
    """Thin wrapper around the Binance Futures Testnet REST API."""

    def __init__(self, api_key: str, api_secret: str, base_url: str = BASE_URL):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")

        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self.api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _sign(self, params: dict) -> dict:
        """Append a valid HMAC-SHA256 signature to *params* and return it."""
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = _RECV_WINDOW
        query_string = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _request(self, method: str, endpoint: str, signed: bool = False, **kwargs) -> Any:
        url = f"{self.base_url}{endpoint}"
        params: dict = kwargs.get("params", {}) or {}
        data: dict = kwargs.get("data", {}) or {}

        if signed:
            if method.upper() in ("GET", "DELETE"):
                params = self._sign(params)
            else:
                data = self._sign(data)

        logger.debug(
            "REQUEST  %s %s | params=%s | data=%s",
            method.upper(),
            endpoint,
            params,
            {k: v for k, v in data.items() if k != "signature"},
        )

        try:
            resp = self._session.request(
                method,
                url,
                params=params if method.upper() in ("GET", "DELETE") else None,
                data=data if method.upper() not in ("GET", "DELETE") else None,
                timeout=10,
            )
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network connection error: %s", exc)
            raise NetworkError(f"Connection failed: {exc}") from exc
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s", exc)
            raise NetworkError(f"Request timed out: {exc}") from exc
        except requests.exceptions.RequestException as exc:
            logger.error("Unexpected requests error: %s", exc)
            raise NetworkError(f"Request error: {exc}") from exc

        logger.debug(
            "RESPONSE %s %s | status=%s | body=%s",
            method.upper(),
            endpoint,
            resp.status_code,
            resp.text[:500],
        )

        try:
            payload = resp.json()
        except ValueError:
            logger.error("Non-JSON response (status %s): %s", resp.status_code, resp.text[:200])
            resp.raise_for_status()
            raise BinanceAPIError(-1, f"Non-JSON response: {resp.text[:200]}")

        if not resp.ok:
            code = payload.get("code", resp.status_code)
            msg = payload.get("msg", resp.text)
            logger.error("API error: code=%s msg=%s", code, msg)
            raise BinanceAPIError(code, msg)

        return payload

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_server_time(self) -> dict:
        return self._request("GET", "/fapi/v1/time")

    def get_exchange_info(self) -> dict:
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_account(self) -> dict:
        return self._request("GET", "/fapi/v2/account", signed=True, params={})

    def new_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: float,
        price: float | None = None,
        time_in_force: str = "GTC",
        stop_price: float | None = None,
    ) -> dict:
        """
        Place a new futures order.

        Parameters
        ----------
        symbol        : e.g. "BTCUSDT"
        side          : "BUY" or "SELL"
        order_type    : "MARKET", "LIMIT", or "STOP_MARKET"
        quantity      : contract quantity
        price         : required for LIMIT; optional for STOP_MARKET
        time_in_force : "GTC" | "IOC" | "FOK"  (ignored for MARKET)
        stop_price    : required for STOP_MARKET
        """
        data: dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }

        if order_type == "LIMIT":
            data["price"] = price
            data["timeInForce"] = time_in_force

        if order_type == "STOP_MARKET":
            data["stopPrice"] = stop_price if stop_price is not None else price

        logger.info(
            "Placing %s %s order | symbol=%s qty=%s price=%s",
            side,
            order_type,
            symbol,
            quantity,
            price,
        )

        return self._request("POST", "/fapi/v1/order", signed=True, data=data)

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        return self._request(
            "DELETE",
            "/fapi/v1/order",
            signed=True,
            params={"symbol": symbol, "orderId": order_id},
        )

    def get_open_orders(self, symbol: str | None = None) -> list:
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", signed=True, params=params)

    def close(self):
        self._session.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
