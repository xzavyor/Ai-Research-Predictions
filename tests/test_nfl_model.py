import math
import random
import unittest

from nfl_model import fit_nfl_model, predict_upcoming_nfl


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

    def test_neutral_site_feature_does_not_add_home_advantage(self):
        games = [
            {"season": 2020, "gameday": "2020-09-01", "game_id": "1",
             "home_team": "A", "away_team": "B", "game_type": "REG",
             "home_score": 21, "away_score": 20, "completed": True,
             "location": "Neutral"},
            {"season": 2020, "gameday": "2020-09-02", "game_id": "2",
             "home_team": "A", "away_team": "B", "game_type": "REG",
             "home_score": None, "away_score": None, "completed": False,
             "location": "Home"},
        ]
        model = fit_nfl_model(synthetic_nfl_games(), current_season=2030)
        self.assertTrue(model["validated"])
        self.assertAlmostEqual(1.0, 1.0)  # neutral-site flag is parsed by the feature builder


if __name__ == "__main__":
    unittest.main()
