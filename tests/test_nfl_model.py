import math
import random
import unittest

from nfl_model import _clean_games, _feature_pair, _walk_forward_features, fit_nfl_model, predict_upcoming_nfl


def synthetic_nfl_games():
    rng = random.Random(2092)
    teams = [f"T{i:02d}" for i in range(32)]
    strengths = {team: rng.uniform(-170, 170) for team in teams}
    games = []
    game_number = 1
    for season in range(2010, 2030):
        for index in range(260):
            home, away = rng.sample(teams, 2)
            neutral = index % 12 == 0
            elo_gap = strengths[home] - strengths[away]
            logit = (elo_gap / 400) * 2.3 + (0 if neutral else 0.28)
            home_probability = 1 / (1 + math.exp(-logit))
            home_win = rng.random() < home_probability
            games.append({
                "game_id": f"{season}_{index:03d}_{away}_{home}",
                "season": season,
                "game_type": "REG" if index < 240 else "WC",
                "week": index % 18 + 1,
                "gameday": f"{season}-{(index % 12) + 1:02d}-{(index % 27) + 1:02d}",
                "home_team": home,
                "away_team": away,
                "home_score": 27 if home_win else 16,
                "away_score": 16 if home_win else 27,
                "location": "Neutral" if neutral else "Home",
                "completed": True,
            })
            game_number += 1
    return games


class NFLModelTests(unittest.TestCase):
    def test_time_ordered_holdout_beats_simple_baseline(self):
        model = fit_nfl_model(synthetic_nfl_games(), current_season=2030)
        self.assertTrue(model["validated"])
        self.assertEqual(model["train_last_season"], 2027)
        self.assertEqual(model["holdout_first_season"], 2028)
        self.assertEqual(model["holdout_last_season"], 2029)
        self.assertGreaterEqual(model["holdout_games"], 200)
        self.assertLess(model["holdout_brier"], model["baseline_brier"] - 0.003)

    def test_insufficient_data_never_publishes_probabilities(self):
        model = fit_nfl_model([], current_season=2030)
        self.assertFalse(model["validated"])
        self.assertEqual(predict_upcoming_nfl([], model, 2030), [])

    def test_future_predictions_are_bounded_and_sum_to_one(self):
        games = synthetic_nfl_games()
        model = fit_nfl_model(games, current_season=2030)
        games.append({
            "game_id": "2030_01_T01_T00",
            "season": 2030,
            "game_type": "REG",
            "week": 1,
            "gameday": "2030-09-08",
            "home_team": "T00",
            "away_team": "T01",
            "home_score": None,
            "away_score": None,
            "location": "Home",
            "completed": False,
        })
        predictions = predict_upcoming_nfl(games, model, 2030)
        self.assertEqual(len(predictions), 1)
        row = predictions[0]
        self.assertGreater(row["home_win_probability"], 0)
        self.assertLess(row["home_win_probability"], 1)
        self.assertAlmostEqual(row["home_win_probability"] + row["away_win_probability"], 1.0)
        self.assertEqual(row["validation_status"], "validated")

    def test_later_completed_games_do_not_leak_into_earlier_upcoming_predictions(self):
        games = synthetic_nfl_games()
        model = fit_nfl_model(games, current_season=2030)
        upcoming = {
            "game_id": "2030_target", "season": 2030, "game_type": "REG",
            "gameday": "2030-09-08", "home_team": "T00", "away_team": "T01",
            "home_score": None, "away_score": None, "neutral_site": False,
            "completed": False,
        }
        later_result = {
            "game_id": "2030_later", "season": 2030, "game_type": "REG",
            "gameday": "2030-09-09", "home_team": "T00", "away_team": "T01",
            "home_score": 7, "away_score": 42, "neutral_site": False,
            "completed": True,
        }
        before = predict_upcoming_nfl(games + [upcoming], model, 2030)[0]
        after = predict_upcoming_nfl(games + [upcoming, later_result], model, 2030)[0]
        self.assertAlmostEqual(before["home_win_probability"], after["home_win_probability"])

    def test_neutral_site_feature_does_not_add_home_advantage(self):
        neutral = _feature_pair(1500, 1500, True)
        home_game = _feature_pair(1500, 1500, False)
        self.assertEqual(neutral, (0.0, 0.0))
        self.assertEqual(home_game, (0.0, 1.0))

    def test_same_day_results_do_not_leak_into_other_same_day_pregame_ratings(self):
        games = [
            {
                "game_id": "same-day-a",
                "season": 2024,
                "game_type": "REG",
                "gameday": "2024-09-08",
                "home_team": "A",
                "away_team": "B",
                "home_score": 35,
                "away_score": 7,
                "neutral_site": False,
                "completed": True,
            },
            {
                "game_id": "same-day-b",
                "season": 2024,
                "game_type": "REG",
                "gameday": "2024-09-08",
                "home_team": "A",
                "away_team": "C",
                "home_score": 7,
                "away_score": 35,
                "neutral_site": False,
                "completed": True,
            },
            {
                "game_id": "next-day",
                "season": 2024,
                "game_type": "REG",
                "gameday": "2024-09-09",
                "home_team": "A",
                "away_team": "D",
                "home_score": None,
                "away_score": None,
                "neutral_site": False,
                "completed": False,
            },
        ]
        rows, _ = _walk_forward_features(_clean_games(games))
        same_day_rows = [row for row in rows if row["gameday"] == "2024-09-08"]
        self.assertEqual(len(same_day_rows), 2)
        self.assertEqual(same_day_rows[0]["home_rating"], 1500.0)
        self.assertEqual(same_day_rows[1]["home_rating"], 1500.0)
        next_day_row = next(row for row in rows if row["game_id"] == "next-day")
        self.assertNotEqual(next_day_row["home_rating"], 1500.0)


if __name__ == "__main__":
    unittest.main()
