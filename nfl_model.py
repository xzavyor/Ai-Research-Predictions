"""Time-ordered, testable Elo model for NFL games from the CC BY nflverse schedule release.

The model uses only game dates, team identifiers, final scores and neutral-site
status. It does not ingest the schedule's bookmaker line columns.
"""
from __future__ import annotations

from datetime import date
import math
from typing import Any


MODEL_VERSION = "nfl-elo-logistic-v2"
MIN_TRAIN_GAMES = 500
MIN_HOLDOUT_GAMES = 200
MIN_BRIER_IMPROVEMENT = 0.003
INITIAL_ELO = 1500.0
HOME_ADVANTAGE = 55.0
K_FACTOR = 20.0
OFFSEASON_REGRESSION = 0.75


def _number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _sigmoid(value: float) -> float:
    value = max(-30.0, min(30.0, value))
    return 1.0 / (1.0 + math.exp(-value))


def _clean_games(games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned = []
    for game in games:
        home = str(game.get("home_team") or "").strip()
        away = str(game.get("away_team") or "").strip()
        try:
            season = int(game.get("season"))
        except (TypeError, ValueError):
            continue
        game_type = str(game.get("game_type") or "").upper()
        if not home or not away or home == away or game_type not in {"REG", "WC", "DIV", "CON", "SB"}:
            continue
        home_score = _number(game.get("home_score"))
        away_score = _number(game.get("away_score"))
        completed = (
            bool(game.get("completed"))
            if game.get("completed") is not None
            else home_score is not None and away_score is not None
        )
        if completed and (home_score is None or away_score is None or home_score == away_score):
            continue
        game_day = str(game.get("gameday") or game.get("start_date") or "")
        cleaned.append({
            "game_id": str(game.get("game_id") or ""),
            "season": season,
            "game_type": game_type,
            "week": game.get("week"),
            "gameday": game_day[:10],
            "home_team": home,
            "away_team": away,
            "home_score": home_score,
            "away_score": away_score,
            "neutral_site": bool(game.get("neutral_site")) or str(game.get("location") or "").lower() == "neutral",
            "completed": completed,
        })
    cleaned.sort(key=lambda item: (item["gameday"], item["season"], item["game_id"]))
    return cleaned


def _feature_pair(home_rating: float, away_rating: float, neutral: bool) -> tuple[float, float]:
    return (
        max(-4.0, min(4.0, (home_rating - away_rating) / 400.0)),
        0.0 if neutral else 1.0,
    )


def _walk_forward_features(games: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, float]]:
    ratings: dict[str, float] = {}
    prepared: list[dict[str, Any]] = []
    current_season: int | None = None

    # Group by calendar date. Every game on the same date uses the same
    # pre-date team ratings; results are applied only after the full day's
    # feature rows are created, preventing same-day information leakage.
    by_date: dict[str, list[dict[str, Any]]] = {}
    for game in games:
        by_date.setdefault(str(game.get("gameday") or ""), []).append(game)

    for gameday in sorted(by_date):
        day_games = by_date[gameday]
        day_seasons = sorted({int(game["season"]) for game in day_games})
        season = day_seasons[0] if day_seasons else current_season
        if season is not None and current_season is not None and season != current_season:
            for team, rating in list(ratings.items()):
                ratings[team] = INITIAL_ELO + OFFSEASON_REGRESSION * (rating - INITIAL_ELO)
        if season is not None:
            current_season = season

        day_updates: list[tuple[str, str, float, float]] = []
        for game in day_games:
            home = game["home_team"]
            away = game["away_team"]
            home_rating = ratings.get(home, INITIAL_ELO)
            away_rating = ratings.get(away, INITIAL_ELO)
            x_elo, x_home = _feature_pair(home_rating, away_rating, game["neutral_site"])
            prepared.append({
                **game,
                "x_elo": x_elo,
                "x_home": x_home,
                "home_rating": home_rating,
                "away_rating": away_rating,
            })

            if not game["completed"]:
                continue

            home_score = float(game["home_score"])
            away_score = float(game["away_score"])
            margin = home_score - away_score
            actual = 1.0 if margin > 0 else 0.0
            elo_difference = home_rating + (0 if game["neutral_site"] else HOME_ADVANTAGE) - away_rating
            expected = 1.0 / (1.0 + 10.0 ** (-elo_difference / 400.0))
            mov_multiplier = math.log(abs(margin) + 1.0) * (
                2.2 / (2.2 + 0.001 * abs(home_rating - away_rating))
            )
            update = K_FACTOR * mov_multiplier * (actual - expected)
            day_updates.append((home, away, home_rating + update, away_rating - update))

        for home, away, home_after, away_after in day_updates:
            ratings[home] = home_after
            ratings[away] = away_after

    return prepared, ratings


def _fit_parameters(train: list[dict[str, Any]], epochs: int = 1600) -> tuple[float, float, float]:
    beta0 = 0.0
    beta_elo = math.log(10.0)
    beta_home = 0.25
    count = max(1, len(train))
    learning_rate = 0.05
    regularization = 0.0005

    for _ in range(epochs):
        gradient0 = gradient_elo = gradient_home = 0.0
        for row in train:
            p = _sigmoid(beta0 + beta_elo * row["x_elo"] + beta_home * row["x_home"])
            error = p - row["label"]
            gradient0 += error
            gradient_elo += error * row["x_elo"]
            gradient_home += error * row["x_home"]
        beta0 -= learning_rate * gradient0 / count
        beta_elo -= learning_rate * (gradient_elo / count + regularization * beta_elo)
        beta_home -= learning_rate * (gradient_home / count + regularization * beta_home)
        beta0 = max(-3.0, min(3.0, beta0))
        beta_elo = max(0.05, min(8.0, beta_elo))
        beta_home = max(-1.5, min(1.5, beta_home))
    return beta0, beta_elo, beta_home


def _metrics(
    rows: list[dict[str, Any]],
    parameters: tuple[float, float, float],
    baseline: float,
) -> dict[str, float]:
    beta0, beta_elo, beta_home = parameters
    if not rows:
        return {"brier": 1.0, "baseline_brier": 1.0, "accuracy": 0.0, "log_loss": 20.0}
    brier = baseline_brier = accuracy = log_loss = 0.0
    for row in rows:
        p = _sigmoid(beta0 + beta_elo * row["x_elo"] + beta_home * row["x_home"])
        y = row["label"]
        safe_p = max(1e-9, min(1.0 - 1e-9, p))
        brier += (p - y) ** 2
        baseline_brier += (baseline - y) ** 2
        accuracy += float((p >= 0.5) == (y >= 0.5))
        log_loss -= y * math.log(safe_p) + (1 - y) * math.log(1 - safe_p)
    n = len(rows)
    return {
        "brier": brier / n,
        "baseline_brier": baseline_brier / n,
        "accuracy": accuracy / n,
        "log_loss": log_loss / n,
    }


def fit_nfl_model(games: list[dict[str, Any]], current_season: int) -> dict[str, Any]:
    cleaned = _clean_games(games)
    prepared, _ = _walk_forward_features(cleaned)
    completed_rows = [
        {**row, "label": 1.0 if float(row["home_score"]) > float(row["away_score"]) else 0.0}
        for row in prepared if row["completed"]
    ]
    train_end = current_season - 3
    holdout_start = current_season - 2
    train = [row for row in completed_rows if row["season"] <= train_end]
    holdout = [row for row in completed_rows if holdout_start <= row["season"] < current_season]

    if len(train) < MIN_TRAIN_GAMES or len(holdout) < MIN_HOLDOUT_GAMES:
        return {
            "status": "warming_up",
            "validated": False,
            "model_version": MODEL_VERSION,
            "train_games": len(train),
            "holdout_games": len(holdout),
            "holdout_brier": None,
            "baseline_brier": None,
            "holdout_accuracy": None,
            "parameters": None,
        }

    baseline = sum(row["label"] for row in train) / len(train)
    parameters = _fit_parameters(train)
    metrics = _metrics(holdout, parameters, baseline)
    validated = metrics["brier"] <= metrics["baseline_brier"] - MIN_BRIER_IMPROVEMENT

    return {
        "status": "validated" if validated else "research_only",
        "validated": validated,
        "model_version": MODEL_VERSION,
        "train_games": len(train),
        "holdout_games": len(holdout),
        "holdout_brier": metrics["brier"],
        "baseline_brier": metrics["baseline_brier"],
        "holdout_accuracy": metrics["accuracy"],
        "holdout_log_loss": metrics["log_loss"],
        "parameters": parameters,
        "train_first_season": min(row["season"] for row in train),
        "train_last_season": max(row["season"] for row in train),
        "holdout_first_season": min(row["season"] for row in holdout),
        "holdout_last_season": max(row["season"] for row in holdout),
    }


def predict_upcoming_nfl(
    games: list[dict[str, Any]],
    model: dict[str, Any],
    current_season: int,
) -> list[dict[str, Any]]:
    if not model.get("validated") or not model.get("parameters"):
        return []
    cleaned = _clean_games(games)
    prepared, _ = _walk_forward_features(cleaned)
    # Use each fixture's own pregame Elo snapshot. Reusing the final ratings
    # would leak results from later games into earlier postponed/upcoming games.
    prepared_by_id = {row["game_id"]: row for row in prepared if row["game_id"]}
    beta0, beta_elo, beta_home = model["parameters"]
    output = []
    today = date.today().isoformat()

    for game in cleaned:
        if game["completed"] or game["season"] != current_season or game["gameday"] < today:
            continue
        features = prepared_by_id.get(game["game_id"])
        if features is None:
            continue
        x_elo, x_home = features["x_elo"], features["x_home"]
        p_home = max(0.01, min(0.99, _sigmoid(beta0 + beta_elo * x_elo + beta_home * x_home)))
        output.append({
            "game_id": game["game_id"],
            "season": game["season"],
            "game_type": game["game_type"],
            "week": game["week"],
            "gameday": game["gameday"],
            "home_team": game["home_team"],
            "away_team": game["away_team"],
            "neutral_site": game["neutral_site"],
            "home_win_probability": p_home,
            "away_win_probability": 1.0 - p_home,
            "model_version": model["model_version"],
            "training_games": model["train_games"],
            "holdout_games": model["holdout_games"],
            "holdout_brier": model["holdout_brier"],
            "baseline_brier": model["baseline_brier"],
            "holdout_accuracy": model["holdout_accuracy"],
            "validation_status": "validated",
        })
    return output
