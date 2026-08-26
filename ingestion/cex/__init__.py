"""Lazy public imports for the centralized-exchange collectors."""

from importlib import import_module

__all__ = [
    "OHLCVCollector",
    "OHLCVCollectionReceipt",
    "TickerCollector",
    "OrderBookCollector",
    "DerivativesCollector",
]

_IMPORTS = {
    "OHLCVCollector": (".ohlcv_collector", "OHLCVCollector"),
    "OHLCVCollectionReceipt": (".ohlcv_collector", "OHLCVCollectionReceipt"),
    "TickerCollector": (".ticker_collector", "TickerCollector"),
    "OrderBookCollector": (".orderbook_collector", "OrderBookCollector"),
    "DerivativesCollector": (".derivatives_collector", "DerivativesCollector"),
}


def __getattr__(name):
    try:
        module_name, attribute_name = _IMPORTS[name]
    except KeyError as exc:
        raise AttributeError(name) from exc
    return getattr(import_module(module_name, __name__), attribute_name)
