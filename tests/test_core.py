import unittest

from risk_manager import (
    MAX_EXPOSURE_CENTS,
    MAX_TRADE_CENTS,
    STARTING_BALANCE_CENTS,
    check_trade,
    get_available_balance,
)
from strategy import analyze_markets
from trade_planner import contract_scenario


class RiskManagerTests(unittest.TestCase):
    def test_practice_limits_are_conservative(self):
        self.assertEqual(STARTING_BALANCE_CENTS, 100000)
        self.assertEqual(MAX_TRADE_CENTS, 5000)
        self.assertEqual(MAX_EXPOSURE_CENTS, 20000)

    def test_position_over_50_dollars_is_rejected(self):
        allowed, _ = check_trade(51, 100, [])
        self.assertFalse(allowed)

    def test_small_practice_position_is_accepted(self):
        allowed, _ = check_trade(40, 5, [])
        self.assertTrue(allowed)

    def test_available_balance_starts_at_1000(self):
        self.assertEqual(get_available_balance([]), 100000)


class ResearchRankingTests(unittest.TestCase):
    def test_empty_market_data_returns_empty_frame(self):
        self.assertTrue(analyze_markets([]).empty)

    def test_invalid_quotes_are_excluded(self):
        markets = [{
            "ticker": "BAD",
            "title": "Invalid quote",
            "yes_bid_dollars": "0.0000",
            "yes_ask_dollars": "0.0000",
        }]
        self.assertTrue(analyze_markets(markets).empty)

    def test_valid_quotes_are_ranked_without_prediction_claim(self):
        markets = [{
            "ticker": "TEST-ONE",
            "title": "Test event",
            "yes_bid_dollars": "0.4000",
            "yes_ask_dollars": "0.4200",
            "volume_fp": "100",
            "volume_24h_fp": "20",
            "open_interest_fp": "50",
            "liquidity_dollars": "12",
        }]
        result = analyze_markets(markets)
        self.assertEqual(len(result), 1)
        self.assertIn("research_score", result.columns)
        self.assertNotIn("predicted_probability", result.columns)


class ContractScenarioTests(unittest.TestCase):
    def test_yes_cost_and_max_profit(self):
        result = contract_scenario("YES", 40, 42, 2)
        self.assertEqual(result["cost_cents"], 84)
        self.assertEqual(result["max_profit_cents"], 116)

    def test_no_cost_uses_complementary_yes_bid(self):
        result = contract_scenario("NO", 40, 42, 2)
        self.assertEqual(result["entry_price_cents"], 60)
        self.assertEqual(result["cost_cents"], 120)


if __name__ == "__main__":
    unittest.main()
