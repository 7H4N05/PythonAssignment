"""
Binance Futures Testnet REST API client.

Wraps all HMAC-SHA256 signed requests to the Binance Futures Testnet
(https://testnet.binancefuture.com) with structured logging.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests

from .logging_config import get_logger

logger = get_logger("client")

# ── Constants ────────────────────────────────────────────────────────────────

BASE_URL = "https://testnet.binancefuture.com"
RECV_WINDOW = 5000  # ms — tolerance for server time drift


# ── Exceptions ───────────────────────────────────────────────────────────────

class BinanceAPIError(Exception):
    """Raised when the Binance API returns an error response."""

    def __init__(self, code: int, msg: str, status_code: int = 0) -> None:
        self.code = code
        self.msg = msg
        self.status_code = status_code
        super().__init__(f"[HTTP {status_code}] Binance API Error {code}: {msg}")


class NetworkError(Exception):
    """Raised on network-level failures (timeout, connection refused, etc.)."""


# ── Client ───────────────────────────────────────────────────────────────────

class BinanceFuturesClient:
    """
    Thin authenticated wrapper around the Binance Futures REST API.

    Args:
        api_key: Your Binance Futures Testnet API key.
        api_secret: Your Binance Futures Testnet API secret.
        base_url: API base URL (defaults to testnet).
        timeout: HTTP request timeout in seconds.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = BASE_URL,
        timeout: int = 10,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("API key and secret must not be empty.")

        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        logger.info("BinanceFuturesClient initialised — base_url=%s", self._base_url)

    # ── Private helpers ───────────────────────────────────────────────────────

    def _sign(self, params: dict) -> dict:
        """Append a HMAC-SHA256 signature to the parameter dict."""
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = RECV_WINDOW
        query_string = urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[dict] = None,
        signed: bool = False,
    ) -> Dict[str, Any]:
        """
        Execute an HTTP request and return the parsed JSON response.

        Args:
            method: HTTP verb ('GET', 'POST', 'DELETE').
            endpoint: API path (e.g. '/fapi/v1/order').
            params: Query / body parameters.
            signed: Whether to HMAC-sign the request.

        Returns:
            Parsed JSON response as a dict.

        Raises:
            BinanceAPIError: On non-2xx API responses.
            NetworkError: On connection / timeout failures.
        """
        params = params or {}
        if signed:
            params = self._sign(params)

        url = f"{self._base_url}{endpoint}"
        logger.debug("→ %s %s  params=%s", method, url, {k: v for k, v in params.items() if k != "signature"})

        try:
            response = self._session.request(
                method,
                url,
                params=params if method == "GET" else None,
                data=params if method != "GET" else None,
                timeout=self._timeout,
            )
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s %s", method, url)
            raise NetworkError(f"Request timed out after {self._timeout}s: {exc}") from exc
        except requests.exceptions.ConnectionError as exc:
            logger.error("Connection error: %s %s — %s", method, url, exc)
            raise NetworkError(f"Connection failed: {exc}") from exc
        except requests.exceptions.RequestException as exc:
            logger.error("Unexpected request error: %s", exc)
            raise NetworkError(f"Unexpected network error: {exc}") from exc

        logger.debug("← HTTP %s  body=%s", response.status_code, response.text[:500])

        # Parse JSON
        try:
            data = response.json()
        except ValueError:
            logger.error("Non-JSON response received: %s", response.text[:200])
            raise BinanceAPIError(-1, f"Non-JSON response: {response.text[:200]}", response.status_code)

        # Detect API-level errors
        if not response.ok or (isinstance(data, dict) and "code" in data and data["code"] < 0):
            code = data.get("code", response.status_code)
            msg = data.get("msg", "Unknown error")
            logger.error("API error — code=%s msg=%s", code, msg)
            raise BinanceAPIError(code, msg, response.status_code)

        logger.debug("Request successful — %s %s", method, endpoint)
        return data

    # ── Public API methods ────────────────────────────────────────────────────

    def get_account_info(self) -> Dict[str, Any]:
        """Fetch futures account information (balances, positions, etc.)."""
        logger.info("Fetching account info…")
        return self._request("GET", "/fapi/v2/account", signed=True)

    def get_exchange_info(self) -> Dict[str, Any]:
        """Fetch exchange info (symbols, filters, precision rules)."""
        logger.info("Fetching exchange info…")
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_symbol_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Return the exchange-info entry for a specific symbol.

        Args:
            symbol: Trading pair (e.g. 'BTCUSDT').

        Returns:
            Symbol info dict or None if not found.
        """
        info = self.get_exchange_info()
        for sym in info.get("symbols", []):
            if sym["symbol"] == symbol.upper():
                return sym
        return None

    def place_order(self, **params) -> Dict[str, Any]:
        """
        Place a new futures order.

        Keyword Args:
            symbol (str): Trading pair.
            side (str): 'BUY' or 'SELL'.
            type (str): 'MARKET', 'LIMIT', 'STOP_MARKET', 'STOP'.
            quantity (float): Order quantity.
            price (float, optional): Limit price.
            stopPrice (float, optional): Stop trigger price.
            timeInForce (str, optional): 'GTC', 'IOC', 'FOK'. Default 'GTC' for LIMIT.
            reduceOnly (bool, optional): Reduce-only flag.

        Returns:
            Order response dict from Binance.
        """
        # Set timeInForce for LIMIT / STOP orders
        if params.get("type") in {"LIMIT", "STOP"} and "timeInForce" not in params:
            params["timeInForce"] = "GTC"

        # Rename 'quantity' → 'quantity' (Binance uses 'quantity' directly)
        # and 'stop_price' → 'stopPrice'
        if "stop_price" in params:
            params["stopPrice"] = params.pop("stop_price")

        # Round quantity and price to reasonable precision
        if "quantity" in params:
            params["quantity"] = f"{float(params['quantity']):.3f}"
        if "price" in params:
            params["price"] = f"{float(params['price']):.2f}"
        if "stopPrice" in params:
            params["stopPrice"] = f"{float(params['stopPrice']):.2f}"

        logger.info(
            "Placing order — symbol=%s side=%s type=%s qty=%s",
            params.get("symbol"),
            params.get("side"),
            params.get("type"),
            params.get("quantity"),
        )
        return self._request("POST", "/fapi/v1/order", params=params, signed=True)

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """
        Fetch all open orders (optionally filtered by symbol).

        Args:
            symbol: Optional symbol filter.

        Returns:
            List of open order dicts.
        """
        params = {}
        if symbol:
            params["symbol"] = symbol.upper()
        logger.info("Fetching open orders — symbol=%s", symbol or "ALL")
        return self._request("GET", "/fapi/v1/openOrders", params=params, signed=True)

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """
        Cancel an existing order.

        Args:
            symbol: Trading pair.
            order_id: The orderId returned by place_order.

        Returns:
            Cancellation response dict.
        """
        params = {"symbol": symbol.upper(), "orderId": order_id}
        logger.info("Cancelling order — symbol=%s orderId=%s", symbol, order_id)
        return self._request("DELETE", "/fapi/v1/order", params=params, signed=True)

    def get_order_status(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """
        Query the status of an existing order.

        Args:
            symbol: Trading pair.
            order_id: The orderId returned by place_order.

        Returns:
            Order status dict.
        """
        params = {"symbol": symbol.upper(), "orderId": order_id}
        logger.info("Querying order status — symbol=%s orderId=%s", symbol, order_id)
        return self._request("GET", "/fapi/v1/order", params=params, signed=True)
