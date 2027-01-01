import unittest
from unittest.mock import patch

import kalshi_client


class MarketHistoryTests(unittest.TestCase):
    @patch("kalshi_client._get_json")
    @patch("kalshi_client.get_market")
    def test_uses_series_ticker_and_required_time_parameters(self, get_market, get_json):
        get_market.return_value = {"series_ticker": "SERIES"}
        get_json.return_value = {"candlesticks": []}
        result = kalshi_client.get_market_history(
            "SERIES-MARKET", start_ts=1000, end_ts=4600, period_interval=60
        )
        self.assertEqual(result, {"candlesticks": []})
        args, kwargs = get_json.call_args
        self.assertTrue(args[0].endswith("/series/SERIES/markets/SERIES-MARKET/candlesticks"))
        self.assertEqual(kwargs["params"], {
            "start_ts": 1000, "end_ts": 4600, "period_interval": 60
        })

    def test_rejects_unsupported_period(self):
        with self.assertRaises(ValueError):
            kalshi_client.get_market_history("TEST", period_interval=15)

    def test_rejects_range_over_api_limit(self):
        with self.assertRaises(ValueError):
            kalshi_client.get_market_history(
                "TEST", start_ts=0, end_ts=5001 * 60, period_interval=1
            )



class OrderbookQuoteTests(unittest.TestCase):
    @patch("kalshi_client._get_json")
    def test_derives_yes_ask_from_best_no_bid(self, get_json):
        get_json.return_value = {
            "orderbooks": [
                {"orderbook_fp": {
                    "yes_dollars": [["0.3000", "10.00"], ["0.4200", "5.00"]],
                    "no_dollars": [["0.5000", "8.00"], ["0.5500", "4.00"]],
                }}
            ]
        }
        result = kalshi_client.add_orderbook_quotes([{"ticker": "TEST"}])
        self.assertEqual(result[0]["yes_bid_dollars"], "0.4200")
        self.assertEqual(result[0]["yes_ask_dollars"], "0.4500")
        self.assertIn("/markets/orderbooks", get_json.call_args.args[0])

    @patch("kalshi_client._get_json")
    def test_replaces_zero_placeholder_quotes_with_orderbook_prices(self, get_json):
        get_json.return_value = {
            "orderbooks": [{
                "ticker": "PLACEHOLDER",
                "orderbook_fp": {
                    "yes_dollars": [["0.4100", "10.00"]],
                    "no_dollars": [["0.5700", "8.00"]],
                },
            }]
        }
        result = kalshi_client.add_orderbook_quotes([{
            "ticker": "PLACEHOLDER",
            "yes_bid_dollars": "0.0000",
            "yes_ask_dollars": "0.0000",
        }])
        self.assertEqual(result[0]["yes_bid_dollars"], "0.4100")
        self.assertEqual(result[0]["yes_ask_dollars"], "0.4300")

    @patch("kalshi_client._get_json")
    def test_preserves_existing_valid_quotes(self, get_json): 
        get_json.return_value = {
            "orderbooks": [{
                "ticker": "VALID",
                "orderbook_fp": {
                    "yes_dollars": [["0.4100", "10.00"]],
                    "no_dollars": [["0.5700", "8.00"]],
                },
            }]
        }
        result = kalshi_client.add_orderbook_quotes([{
            "ticker": "VALID",
            "yes_bid_dollars": "0.3000",
            "yes_ask_dollars": "0.3500",
        }])
        self.assertEqual(result[0]["yes_bid_dollars"], "0.3000")
        self.assertEqual(result[0]["yes_ask_dollars"], "0.3500")

    @patch("kalshi_client._get_json")
    def test_supports_legacy_integer_cent_orderbooks(self, get_json):
        get_json.return_value = {
            "orderbooks": [{
                "ticker": "LEGACY",
                "orderbook": {"yes": [[30, 3]], "no": [[55, 4]]},
            }]
        }
        result = kalshi_client.add_orderbook_quotes([{"ticker": "LEGACY"}])
        self.assertEqual(result[0]["yes_bid_dollars"], "0.3000")
        self.assertEqual(result[0]["yes_ask_dollars"], "0.4500")

    @patch("kalshi_client._get_json")
    def test_leaves_quotes_missing_when_orderbook_side_is_empty(self, get_json):
        get_json.return_value = {
            "orderbooks": [{"orderbook_fp": {"yes_dollars": [], "no_dollars": []}}]
        }
        result = kalshi_client.add_orderbook_quotes([{"ticker": "EMPTY"}])
        self.assertNotIn("yes_bid_dollars", result[0])
        self.assertNotIn("yes_ask_dollars", result[0])


if __name__ == "__main__":
    unittest.main()
