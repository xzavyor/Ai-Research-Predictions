import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from paper_trader import get_trades, open_trade, settle_trade


class SupabasePaperTradeTests(unittest.TestCase):
    def test_get_trades_always_filters_by_signed_in_user(self):
        query = MagicMock()
        query.select.return_value = query
        query.eq.return_value = query
        query.order.return_value = query
        query.execute.return_value = SimpleNamespace(data=[{
            "id": 3, "ticker": "EVENT", "side": "YES", "entry_price": 40,
            "contracts": 2, "status": "OPEN", "result": 0, "created_at": "2027-01-01T00:00:00Z"
        }])
        client = MagicMock()
        client.table.return_value = query

        result = get_trades("user-123", client=client)

        self.assertEqual(result[0][0], 3)
        client.table.assert_called_once_with("paper_trades")
        query.eq.assert_called_once_with("user_id", "user-123")

    def test_open_trade_uses_authenticated_database_risk_function(self):
        query = MagicMock()
        query.select.return_value = query
        query.eq.return_value = query
        query.order.return_value = query
        query.execute.return_value = SimpleNamespace(data=[])
        client = MagicMock()
        client.table.return_value = query
        client.rpc.return_value.execute.return_value = SimpleNamespace(data=10)

        result = open_trade("EVENT", "YES", 40, 1, user_id="user-123", client=client)

        self.assertEqual(result, 10)
        client.rpc.assert_called_once_with("open_practice_trade", {
            "p_ticker": "EVENT", "p_side": "YES",
            "p_price_cents": 40, "p_contracts": 1,
        })

    def test_settlement_uses_server_owned_identity_and_atomic_rpc(self):
        client = MagicMock()
        client.rpc.return_value.execute.return_value = SimpleNamespace(data=120)

        result = settle_trade(10, "YES", user_id="user-123", client=client)

        self.assertEqual(result, 120)
        client.rpc.assert_called_once_with("settle_practice_trade", {
            "p_trade_id": 10, "p_outcome": "YES",
        })
        self.assertNotIn("user_id", client.rpc.call_args.args[1])

    def test_database_risk_rejection_becomes_a_readable_validation_error(self):
        query = MagicMock()
        query.select.return_value = query
        query.eq.return_value = query
        query.order.return_value = query
        query.execute.return_value = SimpleNamespace(data=[])
        client = MagicMock()
        client.table.return_value = query
        client.rpc.return_value.execute.side_effect = Exception(
            "This position exceeds the $50 practice limit"
        )

        with self.assertRaisesRegex(ValueError, r"\$50 practice limit"):
            open_trade("EVENT", "YES", 99, 50, user_id="user-123", client=client)

    def test_unknown_database_errors_are_not_exposed_to_the_user(self):
        query = MagicMock()
        query.select.return_value = query
        query.eq.return_value = query
        query.order.return_value = query
        query.execute.return_value = SimpleNamespace(data=[])
        client = MagicMock()
        client.table.return_value = query
        client.rpc.return_value.execute.side_effect = Exception(
            "database password or internal SQL detail"
        )

        with self.assertRaisesRegex(ValueError, "Refresh the page and try again"):
            open_trade("EVENT", "YES", 40, 1, user_id="user-123", client=client)


if __name__ == "__main__":
    unittest.main()
