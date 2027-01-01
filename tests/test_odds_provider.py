import unittest

from odds_provider import (
    american_to_decimal,
    american_to_implied_probability,
    build_event_consensus,
    decimal_to_american,
    devig_book_market,
    normalize_upcoming_response,
)


class OddsConversionTests(unittest.TestCase):
    def test_american_probability_conversion(self):
        self.assertAlmostEqual(american_to_implied_probability(-110), 110 / 210)
        self.assertAlmostEqual(american_to_implied_probability(150), 0.4)
        self.assertIsNone(american_to_implied_probability(0))
        self.assertIsNone(american_to_implied_probability("not odds"))

    def test_decimal_conversion_round_trip(self):
        self.assertAlmostEqual(american_to_decimal(-110), 1.9090909, places=6)
        self.assertEqual(decimal_to_american(2.5), 150)
        self.assertEqual(decimal_to_american(1.5), -200)
        self.assertIsNone(decimal_to_american(1.0))


class NoVigTests(unittest.TestCase):
    def test_two_sided_market_removes_book_overround(self):
        result = devig_book_market([
            {"name": "Home", "price": -110},
            {"name": "Away", "price": -110},
        ])
        self.assertAlmostEqual(result["Home"], 0.5)
        self.assertAlmostEqual(result["Away"], 0.5)
        self.assertAlmostEqual(sum(result.values()), 1.0)

    def test_invalid_or_one_sided_market_is_rejected(self):
        self.assertEqual(devig_book_market([{"name": "Home", "price": -110}]), {})
        self.assertEqual(devig_book_market([
            {"name": "Home", "price": 0},
            {"name": "Away", "price": None},
        ]), {})

    def test_consensus_averages_devigged_book_probabilities(self):
        event = {
            "id": "event-1",
            "sport_key": "americanfootball_ncaaf",
            "sport_title": "NCAAF",
            "home_team": "Arkansas",
            "away_team": "Tennessee",
            "commence_time": "2027-01-02T18:00:00Z",
            "bookmakers": [
                {
                    "key": "book-a",
                    "title": "Book A",
                    "last_update": "2027-01-01T18:00:00Z",
                    "markets": [{
                        "key": "h2h",
                        "outcomes": [
                            {"name": "Arkansas", "price": -110},
                            {"name": "Tennessee", "price": -110},
                        ],
                    }],
                },
                {
                    "key": "book-b",
                    "title": "Book B",
                    "last_update": "2027-01-01T18:02:00Z",
                    "markets": [{
                        "key": "h2h",
                        "outcomes": [
                            {"name": "Arkansas", "price": -120},
                            {"name": "Tennessee", "price": 100},
                        ],
                    }],
                },
            ],
        }
        result = build_event_consensus(event)
        self.assertEqual(result["sport_title"], "NCAAF")
        self.assertEqual(result["books_count"], 2)
        self.assertAlmostEqual(sum(result["consensus_probability"].values()), 1.0)
        self.assertIn("Arkansas", result["best_lines"])
        self.assertEqual(result["best_lines"]["Arkansas"]["price_american"], -110)

    def test_response_filters_malformed_events(self):
        result = normalize_upcoming_response([
            {"id": "ok", "home_team": "Home", "away_team": "Away", "bookmakers": []},
            {"id": "broken", "home_team": "", "away_team": "Away"},
            "not an event",
        ])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["event_id"], "ok")

    def test_non_list_response_is_rejected(self):
        with self.assertRaises(Exception):
            normalize_upcoming_response({"error": "bad"})


if __name__ == "__main__":
    unittest.main()
