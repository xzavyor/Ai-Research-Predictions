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

    def test_open_trade_writes_the_authenticated_user_id(self):
        query = MagicMock()
        query.select.return_value = query
        query.eq.return_value = query
        query.order.return_value = query
        query.execute.return_value = SimpleNamespace(data=[])
        insert_query = MagicMock()
        insert_query.insert.return_value = insert_query
        insert_query.execute.return_value = SimpleNamespace(data=[{"id": 10}])
        client = MagicMock()
        client.table.return_value = query
        client.table.side_effect = [query, insert_query]

        result = open_trade("EVENT", "YES", 40, 1, user_id="user-123", client=client)

        self.assertEqual(result, 10)
        insert_query.insert.assert_called_once_with({
            "user_id": "user-123", "ticker": "EVENT", "side": "YES",
            "entry_price": 40, "contracts": 1, "status": "OPEN", "result": 0,
        })

    def test_settle_trade_cannot_read_or_update_another_users_position(self):
        read_query = MagicMock()
        read_query.select.return_value = read_query
        read_query.eq.return_value = read_query
        read_query.limit.return_value = read_query
        read_query.execute.return_value = SimpleNamespace(data=[])
        client = MagicMock()
        client.table.return_value = read_query

        with self.assertRaises(ValueError):
            settle_trade(10, "YES", user_id="other-user", client=client)

        read_query.eq.assert_any_call("user_id", "other-user")
        read_query.execute.assert_called_once()


if __name__ == "__main__":
    unittest.main()
