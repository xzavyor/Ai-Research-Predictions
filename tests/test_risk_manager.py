import unittest

from risk_manager import (
    MAX_EXPOSURE_CENTS,
    MAX_TRADE_CENTS,
    calculate_exposure,
    check_trade,
    get_available_balance,
)


def trade(price, contracts, status="OPEN", result=None):
    return (1, "TEST", "YES", price, contracts, status, result, "2027-01-01")


class RiskManagerTests(unittest.TestCase):
    def test_calculates_only_open_exposure(self):
        trades = [trade(40, 10), trade(50, 5, "SETTLED")]
        self.assertEqual(calculate_exposure(trades), 400)

    def test_rejects_trade_over_contract_limit(self):
        allowed, message = check_trade(60, 51, [])
        self.assertFalse(allowed)
        self.assertIn("Contract limit", message)

    def test_rejects_trade_over_total_exposure_limit(self):
        trades = [trade(50, 311)]
        allowed, message = check_trade(99, 50, trades)
        self.assertFalse(allowed)
        self.assertIn("200", message)

    def test_accepts_trade_within_limits(self):
        allowed, message = check_trade(40, 10, [])
        self.assertTrue(allowed)
        self.assertIn("passed", message)

    def test_rejects_invalid_price_and_contract_count(self):
        self.assertFalse(check_trade(0, 1, [])[0])
        self.assertFalse(check_trade(40, 0, [])[0])
        self.assertFalse(check_trade(40, 51, [])[0])

    def test_available_balance_is_never_negative(self):
        self.assertEqual(get_available_balance([trade(99, 1500)]), 0)

    def test_available_balance_includes_realized_profit_and_loss(self):
        trades = [
            trade(50, 2, "SETTLED", result=100),
            trade(40, 5, "SETTLED", result=-200),
            trade(20, 3, "OPEN"),
        ]
        self.assertEqual(get_available_balance(trades), 99_840)

    def test_rejects_position_when_realized_losses_leave_insufficient_balance(self):
        trades = [trade(99, 1100, "SETTLED", result=-99_950)]
        allowed, message = check_trade(50, 2, trades)
        self.assertFalse(allowed)
        self.assertIn("simulated balance", message.lower())


if __name__ == "__main__":
    unittest.main()
