import os
import tempfile
import unittest
from unittest.mock import patch

import paper_trader


class PaperTraderTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "paper_test.db")
        self.db_patch = patch.object(paper_trader, "DB_NAME", self.db_path)
        self.db_patch.start()
        paper_trader.initialize_database()

    def tearDown(self):
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def test_opens_and_settles_winning_position(self):
        trade_id = paper_trader.open_trade("TEST-MARKET", "YES", 40, 2)
        self.assertEqual(trade_id, 1)
        profit = paper_trader.settle_trade(trade_id, "YES")
        self.assertEqual(profit, 120)
        saved = paper_trader.get_trades()[0]
        self.assertEqual(saved[5], "SETTLED")
        self.assertEqual(saved[6], 120)

    def test_losing_position_has_negative_simulated_result(self):
        trade_id = paper_trader.open_trade("TEST-MARKET", "NO", 60, 1)
        self.assertEqual(paper_trader.settle_trade(trade_id, "YES"), -60)

    def test_rejects_invalid_position_inputs(self):
        for args in [
            ("", "YES", 40, 1),
            ("TEST", "MAYBE", 40, 1),
            ("TEST", "YES", 0, 1),
            ("TEST", "YES", 40, 0),
            ("TEST", "YES", 40, 51),
        ]:
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    paper_trader.open_trade(*args)

    def test_cannot_settle_same_position_twice(self):
        trade_id = paper_trader.open_trade("TEST-MARKET", "YES", 40, 1)
        paper_trader.settle_trade(trade_id, "YES")
        with self.assertRaises(ValueError):
            paper_trader.settle_trade(trade_id, "YES")

    def test_storage_layer_enforces_open_exposure_limit(self):
        for index in range(4):
            paper_trader.open_trade(f"TEST-{index}", "YES", 99, 50)
        with self.assertRaises(ValueError):
            paper_trader.open_trade("TEST-OVER-LIMIT", "YES", 99, 50)

    def test_positions_are_isolated_by_user_id(self):
        alice_trade = paper_trader.open_trade(
            "PRIVATE-EVENT", "YES", 45, 2, user_id="alice"
        )
        self.assertEqual(len(paper_trader.get_trades("alice")), 1)
        self.assertEqual(paper_trader.get_trades("bob"), [])
        with self.assertRaises(ValueError):
            paper_trader.settle_trade(alice_trade, "YES", user_id="bob")
        self.assertEqual(
            paper_trader.get_trades("alice")[0][5],
            "OPEN",
        )

    def test_rejects_fractional_price(self):
        with self.assertRaises(ValueError):
            paper_trader.open_trade("TEST", "YES", 40.5, 1)


if __name__ == "__main__":
    unittest.main()
