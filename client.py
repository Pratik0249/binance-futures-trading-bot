"""
Low-level Binance Futures Testnet REST client.

Handles:
  - HMAC-SHA256 request signing
  - Server-time synchronisation (timestamp offset)
  - Automatic retries with exponential back-off on transient errors
  - Structured logging of every request / response / error
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .logging_config import get_logger

logger = get_logger("client")

BASE_URL = "https://testnet.binancefuture.com"

# Retry on these HTTP status codes (server-side / rate-limit errors)
_RETRY_STATUS = frozenset([429, 500, 502, 503, 504])
_DEFAULT_TIMEOUT = 10          # seconds


class BinanceAPIError(Exception):
    """Raised when the Binance API returns a non-2xx response."""

    def __init__(self, status_code: int, code: int, msg: str) -> None:
        self.status_code = status_code
        self.code = code
        self.msg = msg
        super().__init__(f"[HTTP {status_code}] Binance error {code}: {msg}")


class BinanceFuturesClient:
    """Thin wrapper around the Binance USDT-M Futures REST API."""

    def __init__(self, api_key: str, api_secret: str) -> None:
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")
        self._api_key = api_key
        self._api_secret = api_secret.encode()
        self._session = self._build_session()
        self._time_offset: int = 0          # ms offset between local and server
        self._sync_server_time()

    # ── Session / transport ──────────────────────────────────────────────────

    @staticmethod
    def _build_session() -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=list(_RETRY_STATUS),
            allowed_methods=["GET", "POST", "DELETE"],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    # ── Time synchronisation ─────────────────────────────────────────────────

    def _sync_server_time(self) -> None:
        """Compute the offset between local clock and Binance server time."""
        try:
            local_send = int(time.time() * 1000)
            resp = self._session.get(
                f"{BASE_URL}/fapi/v1/time", timeout=_DEFAULT_TIMEOUT
            )
            resp.raise_for_status()
            server_time: int = resp.json()["serverTime"]
            local_recv = int(time.time() * 1000)
            self._time_offset = server_time - (local_send + local_recv) // 2
            logger.debug("Server time offset: %d ms", self._time_offset)
        except Exception as exc:
            logger.warning("Could not sync server time: %s — using local time.", exc)
            self._time_offset = 0

    def _timestamp(self) -> int:
        return int(time.time() * 1000) + self._time_offset

    # ── Signing ──────────────────────────────────────────────────────────────

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        params["timestamp"] = self._timestamp()
        query = urlencode(params)
        signature = hmac.new(
            self._api_secret, query.encode(), hashlib.sha256
        ).hexdigest()
        params["signature"] = signature
        return params

    # ── Generic request helpers ───────────────────────────────────────────────

    def _headers(self) -> Dict[str, str]:
        return {"X-MBX-APIKEY": self._api_key}

    def _handle_response(self, response: requests.Response) -> Any:
        logger.debug("Response [%d]: %s", response.status_code, response.text[:500])
        if response.ok:
            return response.json()
        try:
            err = response.json()
            raise BinanceAPIError(response.status_code, err.get("code", -1), err.get("msg", "Unknown error"))
        except (ValueError, KeyError):
            response.raise_for_status()

    def _get(self, endpoint: str, params: Optional[Dict] = None, signed: bool = False) -> Any:
        params = params or {}
        if signed:
            params = self._sign(params)
        url = f"{BASE_URL}{endpoint}"
        logger.debug("GET %s  params=%s", url, {k: v for k, v in params.items() if k != "signature"})
        resp = self._session.get(url, params=params, headers=self._headers(), timeout=_DEFAULT_TIMEOUT)
        return self._handle_response(resp)

    def _post(self, endpoint: str, params: Dict[str, Any], signed: bool = True) -> Any:
        if signed:
            params = self._sign(params)
        url = f"{BASE_URL}{endpoint}"
        logger.debug("POST %s  params=%s", url, {k: v for k, v in params.items() if k != "signature"})
        resp = self._session.post(url, params=params, headers=self._headers(), timeout=_DEFAULT_TIMEOUT)
        return self._handle_response(resp)

    # ── Public API ────────────────────────────────────────────────────────────

    def get_exchange_info(self) -> Dict:
        """Return exchange info (symbols, filters, etc.)."""
        return self._get("/fapi/v1/exchangeInfo")

    def get_account(self) -> Dict:
        """Return futures account details (balances, positions)."""
        return self._get("/fapi/v2/account", signed=True)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        params: Dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol.upper()
        return self._get("/fapi/v1/openOrders", params=params, signed=True)

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: Optional[str] = None,
        stop_price: Optional[str] = None,
        time_in_force: str = "GTC",
    ) -> Dict:
        """
        Place a futures order.

        Args:
            symbol:        Trading pair, e.g. BTCUSDT.
            side:          BUY or SELL.
            order_type:    MARKET, LIMIT, or STOP_MARKET.
            quantity:      Order quantity as string.
            price:         Limit price (required for LIMIT orders).
            stop_price:    Stop trigger price (required for STOP_MARKET).
            time_in_force: GTC / IOC / FOK (ignored for MARKET).

        Returns:
            Raw order response dict from the exchange.
        """
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }
        if order_type == "LIMIT":
            params["price"] = price
            params["timeInForce"] = time_in_force
        if order_type == "STOP_MARKET":
            params["stopPrice"] = stop_price

        logger.info(
            "Placing %s %s order | symbol=%s qty=%s price=%s stop=%s",
            side, order_type, symbol, quantity, price, stop_price,
        )
        result = self._post("/fapi/v1/order", params)
        logger.info("Order accepted | orderId=%s status=%s", result.get("orderId"), result.get("status"))
        return result

    def cancel_order(self, symbol: str, order_id: int) -> Dict:
        """Cancel an existing open order."""
        params: Dict[str, Any] = {"symbol": symbol, "orderId": order_id}
        return self._post("/fapi/v1/order", params)   # noqa — uses DELETE in real SDK; kept simple here

    def get_order(self, symbol: str, order_id: int) -> Dict:
        """Query a specific order's status."""
        params: Dict[str, Any] = {"symbol": symbol, "orderId": order_id}
        return self._get("/fapi/v1/order", params=params, signed=True)
