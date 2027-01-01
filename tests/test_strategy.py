import unittest

from strategy import analyze_markets


class StrategyTests(unittest.TestCase):
    def test_analyzes_valid_market(self):
        result = analyze_markets([{
            "ticker": "TEST-MARKET", "title": "Test market",
            "yes_bid": 40, "yes_ask": 42, "volume": 100,
            "volume_24h": 20, "open_interest": 50, "liquidity": 100,
        }])
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]["ticker"], "TEST-MARKET")
        self.assertGreaterEqual(result.iloc[0]["research_score"], 0)
        self.assertLessEqual(result.iloc[0]["research_score"], 100)

    def test_skips_missing_prices(self):
        result = analyze_markets([{"ticker": "BAD", "yes_bid": 0, "yes_ask": 0}])
        self.assertTrue(result.empty)

    def test_rejects_invalid_spread(self):
        result = analyze_markets([{"ticker": "BAD", "yes_bid": 60, "yes_ask": 40}])
        self.assertTrue(result.empty)

    def test_adds_transparent_score_components(self):
        result = analyze_markets([
            {"ticker": "A", "yes_bid": 40, "yes_ask": 42, "volume": 10, "volume_24h": 3, "open_interest": 5, "liquidity": 10},
            {"ticker": "B", "yes_bid": 45, "yes_ask": 46, "volume": 100, "volume_24h": 50, "open_interest": 80, "liquidity": 90},
        ])
        for column in ("activity_score", "depth_score", "quote_quality_score", "price_balance_score", "research_note"):
            self.assertIn(column, result.columns)
        self.assertEqual(result.iloc[0]["ticker"], "B")

    def test_single_market_has_defined_score(self):
        result = analyze_markets([{"ticker": "ONE", "yes_bid": 40, "yes_ask": 42}])
        self.assertGreaterEqual(result.iloc[0]["research_score"], 0.0)
        self.assertLessEqual(result.iloc[0]["research_score"], 100.0)


if __name__ == "__main__":
    unittest.main()
