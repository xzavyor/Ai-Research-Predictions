import random
import unittest

from sports_model import fit_cfb_model, predict_upcoming_cfb


def synthetic_games():
    rng = random.Random(714)
    games = []
    game_id = 1
    for season in range(2016, 2026):
        count = 80 if season <= 2023 else 160
        for index in range(count):
            elo_gap = rng.uniform(-420, 420)
            neutral = (index % 5 == 0)
            home_adv = 0.0 if neutral else 0.25
            probability = 1.0 / (1.0 + __import__("math").exp(-max(-20, min(20, 2.3 * elo_gap / 400 + home_adv))))
            home_wins = rng.random() < probability
            home_score = 31 if home_wins else 17
            away_score = 17 if home_wins else 31
            games.append({
                "game_id": game_id,
                "season": season,
                "week": 5,
                "start_date": f"{season}-10-{(index % 27) + 1:02d}T18:00:00Z",
                "completed": True,
                "neutral_site": neutral,
                "home_team": f"Home {index % 30}",
                "away_team": f"Away {index % 30}",
                "home_points": home_score,
                "away_points": away_score,
                "home_pregame_elo": 1500 + elo_gap / 2,
                "away_pregame_elo": 1500 - elo_gap / 2,
                "home_postgame_elo": 1500 + elo_gap / 2 + (18 if home_wins else -18),
                "away_postgame_elo": 1500 - elo_gap / 2 + (-18 if home_wins else 18),
            })
            game_id += 1
    return games


class CollegeFootballModelTests(unittest.TestCase):
    def test_model_uses_time_ordered_holdout_and_improves_baseline(self):
        games = synthetic_games()
        model = fit_cfb_model(games, current_season=2026)
        self.assertTrue(model["validated"])
        self.assertEqual(model["train_last_season"], 2023)
        self.assertEqual(model["holdout_first_season"], 2024)
        self.assertEqual(model["holdout_last_season"], 2025)
        self.assertGreaterEqual(model["holdout_games"], 200)
        self.assertLess(model["holdout_brier"], model["baseline_brier"] - 0.005)

    def test_insufficient_data_does_not_publish_a_prediction(self):
        model = fit_cfb_model([], current_season=2026)
        self.assertFalse(model["validated"])
        upcoming = [{
            "game_id": 42,
            "season": 2026,
            "home_team": "Arkansas",
            "away_team": "Tennessee",
            "completed": False,
            "home_pregame_elo": 1600,
            "away_pregame_elo": 1500,
        }]
        self.assertEqual(predict_upcoming_cfb(upcoming, model, 2026), [])

    def test_validated_model_creates_bounded_probabilities(self):
        games = synthetic_games()
        model = fit_cfb_model(games, current_season=2026)
        upcoming = [{
            "game_id": 9999,
            "season": 2026,
            "week": 1,
            "start_date": "2026-09-01T19:00:00Z",
            "completed": False,
            "neutral_site": False,
            "home_team": "Arkansas",
            "away_team": "Tennessee",
            "home_pregame_elo": 1650,
            "away_pregame_elo": 1500,
        }]
        predictions = predict_upcoming_cfb(upcoming, model, 2026)
        self.assertEqual(len(predictions), 1)
        row = predictions[0]
        self.assertGreater(row["home_win_probability"], 0)
        self.assertLess(row["home_win_probability"], 1)
        self.assertAlmostEqual(
            row["home_win_probability"] + row["away_win_probability"],
            1.0,
        )
        self.assertEqual(row["validation_status"], "validated")

    def test_later_results_do_not_leak_into_earlier_fallback_ratings(self):
        model = fit_cfb_model(synthetic_games(), current_season=2026)
        earlier = {
            "game_id": 20001, "season": 2026, "start_date": "2026-10-01T18:00:00Z",
            "completed": True, "home_team": "Home 0", "away_team": "Away 0",
            "home_postgame_elo": 1600, "away_postgame_elo": 1400,
        }
        upcoming = {
            "game_id": 20002, "season": 2026, "start_date": "2026-11-01T18:00:00Z",
            "completed": False, "neutral_site": True, "home_team": "Home 0",
            "away_team": "Away 0", "home_pregame_elo": None, "away_pregame_elo": None,
        }
        later = {
            "game_id": 20003, "season": 2026, "start_date": "2026-11-10T18:00:00Z",
            "completed": True, "home_team": "Home 0", "away_team": "Away 0",
            "home_postgame_elo": 1100, "away_postgame_elo": 1900,
        }
        before = predict_upcoming_cfb([earlier, upcoming], model, 2026)[0]
        after = predict_upcoming_cfb([earlier, upcoming, later], model, 2026)[0]
        self.assertAlmostEqual(before["home_win_probability"], after["home_win_probability"])

    def test_future_rating_fallback_uses_only_completed_games(self):
        games = synthetic_games()
        model = fit_cfb_model(games, current_season=2026)
        future = {
            "game_id": 12345,
            "season": 2026,
            "start_date": "2026-12-01T19:00:00Z",
            "completed": False,
            "neutral_site": True,
            "home_team": "Home 0",
            "away_team": "Away 0",
            "home_pregame_elo": None,
            "away_pregame_elo": None,
        }
        predictions = predict_upcoming_cfb(games + [future], model, 2026)
        row = next(item for item in predictions if item["game_id"] == 12345)
        self.assertTrue(0 < row["home_win_probability"] < 1)


if __name__ == "__main__":
    unittest.main()
