"""Fail-closed Kalshi market-data adapter.

No public Kalshi market, order-book, candlestick, or account endpoint is
called by this product. Enablement requires written data/ISV and AI permissions
covering the exact user-facing product, followed by separate legal review.
"""
DISABLED_MESSAGE = (
    "Kalshi market-data integration is disabled. Do not enable it with an API "
    "URL or environment flag; written Kalshi authorization and a reviewed "
    "commercial data agreement are required first."
)


def _disabled(*args, **kwargs):
    raise PermissionError(DISABLED_MESSAGE)


def get_open_markets(*args, **kwargs):
    return _disabled(*args, **kwargs)


def add_orderbook_quotes(*args, **kwargs):
    return _disabled(*args, **kwargs)


def get_market(*args, **kwargs):
    return _disabled(*args, **kwargs)


def get_market_history(*args, **kwargs):
    return _disabled(*args, **kwargs)
