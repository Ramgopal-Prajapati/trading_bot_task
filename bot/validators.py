"""
bot/validators.py
------------------
Validation for CLI-supplied order parameters.

Every function here either returns a normalized value or raises
ValueError with a clear, user-facing message. Nothing here talks to
the network -- keeping validation pure makes it trivial to unit test.
"""

VALID_SIDES = {"BUY", "SELL"}
VALID_TYPES = {"MARKET", "LIMIT", "STOP_LIMIT"}


def validate_symbol(symbol):
    if not symbol or not isinstance(symbol, str):
        raise ValueError("Symbol is required, e.g. BTCUSDT.")
    symbol = symbol.strip().upper()
    if not symbol.isalnum():
        raise ValueError(f"Symbol '{symbol}' looks invalid (letters/numbers only), e.g. BTCUSDT.")
    if len(symbol) < 5:
        raise ValueError(f"Symbol '{symbol}' looks too short to be a valid pair, e.g. BTCUSDT.")
    return symbol


def validate_side(side):
    if not side:
        raise ValueError("Side is required: BUY or SELL.")
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(f"Side must be one of {sorted(VALID_SIDES)}, got '{side}'.")
    return side


def validate_order_type(order_type):
    if not order_type:
        raise ValueError("Order type is required: MARKET, LIMIT, or STOP_LIMIT.")
    order_type = order_type.strip().upper()
    if order_type not in VALID_TYPES:
        raise ValueError(f"Order type must be one of {sorted(VALID_TYPES)}, got '{order_type}'.")
    return order_type


def validate_quantity(quantity):
    try:
        quantity = float(quantity)
    except (TypeError, ValueError):
        raise ValueError(f"Quantity must be a number, got '{quantity}'.")
    if quantity <= 0:
        raise ValueError(f"Quantity must be greater than 0, got {quantity}.")
    return quantity


def _validate_positive_float(value, field_name):
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be a number, got '{value}'.")
    if value <= 0:
        raise ValueError(f"{field_name} must be greater than 0, got {value}.")
    return value


def validate_order_input(symbol, side, order_type, quantity, price=None, stop_price=None):
    """
    Validate a full set of CLI order arguments.

    Returns a normalized dict:
        {symbol, side, order_type, quantity, price, stop_price}
    price/stop_price are None unless required and provided.

    Raises ValueError on the first invalid field encountered.
    """
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    order_type = validate_order_type(order_type)
    quantity = validate_quantity(quantity)

    norm_price = None
    norm_stop_price = None

    if order_type in ("LIMIT", "STOP_LIMIT"):
        if price is None:
            raise ValueError(f"--price is required for {order_type} orders.")
        norm_price = _validate_positive_float(price, "price")

    if order_type == "STOP_LIMIT":
        if stop_price is None:
            raise ValueError("--stop-price is required for STOP_LIMIT orders.")
        norm_stop_price = _validate_positive_float(stop_price, "stop_price")

    return {
        "symbol": symbol,
        "side": side,
        "order_type": order_type,
        "quantity": quantity,
        "price": norm_price,
        "stop_price": norm_stop_price,
    }
