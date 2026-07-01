"""
bot/client.py
--------------
Low-level Binance Futures Testnet (USDT-M) REST API client.

This module owns everything related to *talking* to Binance:
    - request signing (HMAC SHA256)
    - sending HTTP requests
    - turning HTTP/JSON errors into clean, typed exceptions

It knows nothing about CLI arguments or order-building logic -- that
lives in orders.py / validators.py. This separation keeps the API layer
reusable and easy to unit test in isolation.
"""

import hashlib
import hmac
import logging
import time
from urllib.parse import urlencode

import requests

logger = logging.getLogger("trading_bot.client")


class BinanceAPIError(Exception):
    """Raised when Binance responds with an HTTP error / API error code."""

    def __init__(self, status_code, code, message):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message} (HTTP {status_code})")


class BinanceNetworkError(Exception):
    """Raised when a request to Binance fails at the network/transport level."""


def _redact(params):
    """Return a copy of params with the signature hidden, for safe logging."""
    redacted = dict(params)
    if "signature" in redacted:
        redacted["signature"] = "***REDACTED***"
    return redacted


class BinanceFuturesClient:
    """
    Thin wrapper around the subset of the Binance Futures Testnet REST API
    needed by this project.

    Endpoints used:
        GET  /fapi/v1/ping          - connectivity check
        GET  /fapi/v2/account       - authenticated credentials check
        GET  /fapi/v1/ticker/price  - current mark price for a symbol
        POST /fapi/v1/order         - place a new order
        GET  /fapi/v1/order         - query an existing order
    """

    RECV_WINDOW = 5000

    def __init__(self, api_key, api_secret, base_url="https://testnet.binancefuture.com", timeout=10):
        if not api_key or not api_secret:
            raise ValueError(
                "API key and secret must be provided. "
                "Set BINANCE_API_KEY and BINANCE_API_SECRET (e.g. in a .env file)."
            )
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        self.session = requests.Session()
        self.session.headers.update({"X-MBX-APIKEY": self.api_key})

    # ------------------------------------------------------------------ #
    # internal helpers
    # ------------------------------------------------------------------ #

    def _sign(self, params):
        query = urlencode(params)
        return hmac.new(
            self.api_secret.encode("utf-8"), query.encode("utf-8"), hashlib.sha256
        ).hexdigest()

    @staticmethod
    def _timestamp():
        return int(time.time() * 1000)

    def _request(self, method, path, params=None, signed=False):
        params = dict(params or {})
        url = f"{self.base_url}{path}"

        if signed:
            params["timestamp"] = self._timestamp()
            params["recvWindow"] = self.RECV_WINDOW
            params["signature"] = self._sign(params)

        logger.info("REQUEST  %s %s params=%s", method, path, _redact(params))

        try:
            response = self.session.request(method, url, params=params, timeout=self.timeout)
        except requests.exceptions.RequestException as exc:
            logger.error("NETWORK ERROR on %s %s -> %s", method, path, exc)
            raise BinanceNetworkError(f"Network error while calling {path}: {exc}") from exc

        try:
            data = response.json()
        except ValueError:
            data = {"raw": response.text}

        if response.status_code >= 400:
            code = data.get("code", response.status_code)
            message = data.get("msg", str(data))
            logger.error(
                "RESPONSE %s %s -> HTTP %s code=%s msg=%s",
                method, path, response.status_code, code, message,
            )
            raise BinanceAPIError(response.status_code, code, message)

        logger.info("RESPONSE %s %s -> HTTP %s body=%s", method, path, response.status_code, data)
        return data

    # ------------------------------------------------------------------ #
    # public API
    # ------------------------------------------------------------------ #

    def ping(self):
        return self._request("GET", "/fapi/v1/ping")

    def check_credentials(self):
        """Authenticated no-op call, useful to verify keys before trading."""
        return self._request("GET", "/fapi/v2/account", signed=True)

    def get_symbol_price(self, symbol):
        data = self._request("GET", "/fapi/v1/ticker/price", {"symbol": symbol})
        return float(data["price"])

    def place_order(self, **kwargs):
        """
        Place an order. kwargs are forwarded as Binance order parameters, e.g.:
            symbol="BTCUSDT", side="BUY", type="MARKET", quantity=0.01
            symbol="BTCUSDT", side="SELL", type="LIMIT", quantity=0.01,
                price=60000, timeInForce="GTC"
        """
        params = {k: v for k, v in kwargs.items() if v is not None}
        return self._request("POST", "/fapi/v1/order", params, signed=True)

    def get_order(self, symbol, order_id):
        return self._request(
            "GET", "/fapi/v1/order", {"symbol": symbol, "orderId": order_id}, signed=True
        )
