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


if __name__ == "__main__":
    unittest.main()
