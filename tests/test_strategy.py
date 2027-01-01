
import unittest

from strategy import analyze_markets


class StrategyTests(unittest.TestCase):

    def test_analyzes_valid_market(self):
        markets = [
            {
                "ticker": "TEST-MARKET",
                "title": "Test market",
                "yes_bid": 40,
                "yes_ask": 42,
                "volume": 100,
                "open_interest": 50,
            }
        ]

        result = analyze_markets(markets)

        self.assertEqual(len(result), 1)
        self.assertEqual(
            result.iloc[0]["ticker"],
            "TEST-MARKET"
        )

    def test_skips_missing_prices(self):
        markets = [
            {
                "ticker": "BAD-MARKET",
                "title": "Missing prices",
                "yes_bid": 0,
                "yes_ask": 0,
            }
        ]

        result = analyze_markets(markets)

        self.assertTrue(result.empty)

    def test_rejects_invalid_spread(self):
        markets = [
            {
                "ticker": "BAD-SPREAD",
                "yes_bid": 60,
                "yes_ask": 40,
                "volume": 100,
                "open_interest": 20,
            }
        ]

        result = analyze_markets(markets)

        self.assertTrue(result.empty)


if __name__ == "__main__":
    unittest.main()
