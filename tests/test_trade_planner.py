import unittest
from trade_planner import contract_scenario


class TradePlannerTests(unittest.TestCase):
    def test_yes_scenario_uses_yes_ask(self):
        result = contract_scenario("YES", 40, 42, 5)
        self.assertEqual(result["entry_price_cents"], 42)
        self.assertEqual(result["cost_cents"], 210)
        self.assertEqual(result["winning_payout_cents"], 500)
        self.assertEqual(result["max_profit_cents"], 290)
        self.assertEqual(result["max_loss_cents"], 210)

    def test_no_scenario_uses_complement_of_yes_bid(self):
        result = contract_scenario("NO", 40, 42, 2)
        self.assertEqual(result["entry_price_cents"], 60)
        self.assertEqual(result["cost_cents"], 120)
        self.assertEqual(result["max_profit_cents"], 80)

    def test_custom_limit_price_controls_cost_and_return(self):
        result = contract_scenario("YES", 40, 42, 3, limit_price_cents=35)
        self.assertEqual(result["entry_price_cents"], 35)
        self.assertEqual(result["cost_cents"], 105)
        self.assertEqual(result["max_profit_cents"], 195)

    def test_rounds_fractional_cent_quotes_to_whole_cent_entry(self):
        result = contract_scenario("YES", 40.2, 42.4, 3)
        self.assertEqual(result["entry_price_cents"], 42)
        self.assertEqual(result["cost_cents"], 126)

    def test_rejects_invalid_side_quotes_and_contracts(self):
        for args in [("MAYBE", 40, 42, 1), ("YES", 0, 42, 1), ("YES", 40, 42, 0), ("YES", 40, 42, 1.5)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                contract_scenario(*args)


if __name__ == "__main__":
    unittest.main()
