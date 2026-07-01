"""
bot/orders.py
--------------
Sits between the CLI layer and the low-level Binance client:
    - turns validated, normalized CLI input into a Binance order payload
    - places the order through the client
    - formats clean, human-readable request/response summaries

Keeping this separate from client.py means the API wrapper stays
generic, and this module stays free of any HTTP/requests details.
"""

import logging

from .client import BinanceAPIError, BinanceNetworkError

logger = logging.getLogger("trading_bot.orders")


class OrderManager:
    def __init__(self, client):
        self.client = client

    def build_order_params(self, order):
        """Translate normalized CLI input into Binance API order parameters."""
        params = {
            "symbol": order["symbol"],
            "side": order["side"],
            "quantity": order["quantity"],
        }

        if order["order_type"] == "MARKET":
            params["type"] = "MARKET"

        elif order["order_type"] == "LIMIT":
            params["type"] = "LIMIT"
            params["price"] = order["price"]
            params["timeInForce"] = "GTC"

        elif order["order_type"] == "STOP_LIMIT":
            # Binance's native order type for a stop-limit order is "STOP"
            params["type"] = "STOP"
            params["price"] = order["price"]
            params["stopPrice"] = order["stop_price"]
            params["timeInForce"] = "GTC"

        return params

    def place_order(self, order):
        """
        order: normalized dict produced by validators.validate_order_input

        Returns (success: bool, response_or_error: dict) -- never raises,
        so the CLI layer can always print a clean result.
        """
        params = self.build_order_params(order)
        logger.info("Placing order with params: %s", params)

        try:
            response = self.client.place_order(**params)
            logger.info(
                "Order placed successfully: orderId=%s status=%s",
                response.get("orderId"), response.get("status"),
            )
            return True, response

        except BinanceAPIError as exc:
            logger.error("Order rejected by Binance: %s", exc)
            return False, {"error": exc.message, "code": exc.code}

        except BinanceNetworkError as exc:
            logger.error("Order failed due to a network error: %s", exc)
            return False, {"error": str(exc)}


def format_request_summary(order):
    lines = [
        "Order Request",
        "-" * 40,
        f"Symbol:     {order['symbol']}",
        f"Side:       {order['side']}",
        f"Type:       {order['order_type']}",
        f"Quantity:   {order['quantity']}",
    ]
    if order.get("price") is not None:
        lines.append(f"Price:      {order['price']}")
    if order.get("stop_price") is not None:
        lines.append(f"Stop Price: {order['stop_price']}")
    return "\n".join(lines)


def format_response_summary(success, response):
    lines = ["", "Order Result", "-" * 40]
    if success:
        lines.append("Result:       SUCCESS")
        lines.append(f"Order ID:     {response.get('orderId')}")
        lines.append(f"Status:       {response.get('status')}")
        lines.append(f"Executed Qty: {response.get('executedQty')}")
        avg_price = response.get("avgPrice")
        if avg_price is not None:
            lines.append(f"Avg Price:    {avg_price}")
    else:
        lines.append("Result:       FAILED")
        lines.append(f"Error:        {response.get('error')}")
        if response.get("code") is not None:
            lines.append(f"Error Code:   {response.get('code')}")
    return "\n".join(lines)
