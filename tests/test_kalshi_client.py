import unittest

from kalshi_client import (
    DISABLED_MESSAGE,
    add_orderbook_quotes,
    get_market,
    get_market_history,
    get_open_markets,
)


class KalshiMarketDataDisabledTests(unittest.TestCase):
    def test_all_live_data_methods_fail_closed(self):
        methods = [
            lambda: get_open_markets(),
            lambda: add_orderbook_quotes([]),
            lambda: get_market("SAMPLE"),
            lambda: get_market_history("SAMPLE"),
        ]
        for method in methods:
            with self.subTest(method=method):
                with self.assertRaisesRegex(PermissionError, "written Kalshi authorization"):
                    method()


if __name__ == "__main__":
    unittest.main()
