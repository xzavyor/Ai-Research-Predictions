"""Leakage-aware, calibrated Elo baseline for college-football outcomes.

This is deliberately conservative: it trains on older seasons, tests on the
two most recent completed seasons, and only publishes probabilities when the
out-of-sample Brier score beats a historical-rate baseline by a small margin.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any


MODEL_VERSION = "cfbd-elo-logistic-v2"
MIN_TRAIN_GAMES = 500
MIN_HOLDOUT_GAMES = 200
MIN_BRIER_IMPROVEMENT = 0.005


def _number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _feature(home_elo: float, away_elo: float, neutral: bool) -> tuple[float, float]:
    return (max(-3.0, min(3.0, (home_elo - away_elo) / 400.0)), 0.0 if neutral else 1.0)


def _sigmoid(value: float) -> float:
    value = max(-30.0, min(30.0, value))
    return 1.0 / (1.0 + math.exp(-value))


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _clean_completed_games(games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned = []
    for game in games:
        if not game.get("completed"):
            continue
        home_elo = _number(game.get("home_pregame_elo"))
        away_elo = _number(game.get("away_pregame_elo"))
        home_points = _number(game.get("home_points"))
        away_points = _number(game.get("away_points"))
        season = game.get("season")
        try:
            season = int(season)
        except (TypeError, ValueError):
            continue
        if None in (home_elo, away_elo, home_points, away_points) or home_points == away_points:
            continue
        x1, x2 = _feature(home_elo, away_elo, bool(game.get("neutral_site")))
        cleaned.append({
            "season": season,
            "x1": x1,
            "x2": x2,
            "label": 1.0 if home_points > away_points else 0.0,
        })
    return cleaned


def _fit(train: list[dict[str, Any]], epochs: int = 1800) -> tuple[float, float, float]:
    # Features: Elo difference in 400-point units and non-neutral home advantage.
    # Initialize at the conventional Elo slope, then fit a logistic calibration.
    beta0, beta_elo, beta_home = 0.0, math.log(10.0), 0.30
    n = max(1, len(train))
    learning_rate = 0.06
    regularization = 0.0005

    for _ in range(epochs):
        grad0 = grad_elo = grad_home = 0.0
        for row in train:
            probability = _sigmoid(beta0 + beta_elo * row["x1"] + beta_home * row["x2"])
            error = probability - row["label"]
            grad0 += error
            grad_elo += error * row["x1"]
            grad_home += error * row["x2"]
        beta0 -= learning_rate * grad0 / n
        beta_elo -= learning_rate * (grad_elo / n + regularization * beta_elo)
        beta_home -= learning_rate * (grad_home / n + regularization * beta_home)
        beta0 = max(-3.0, min(3.0, beta0))
        beta_elo = max(0.05, min(8.0, beta_elo))
        beta_home = max(-1.5, min(1.5, beta_home))
    return beta0, beta_elo, beta_home


def _metrics(rows: list[dict[str, Any]], parameters: tuple[float, float, float], baseline: float) -> dict[str, float]:
    beta0, beta_elo, beta_home = parameters
    if not rows:
        return {"brier": 1.0, "baseline_brier": 1.0, "accuracy": 0.0, "log_loss": 20.0}
    brier = log_loss = correct = 0.0
    for row in rows:
        p = _sigmoid(beta0 + beta_elo * row["x1"] + beta_home * row["x2"])
        y = row["label"]
        p_safe = max(1e-9, min(1.0 - 1e-9, p))
        brier += (p - y) ** 2
        log_loss -= y * math.log(p_safe) + (1 - y) * math.log(1 - p_safe)
        correct += float((p >= 0.5) == (y >= 0.5))
    n = len(rows)
    return {
        "brier": brier / n,
        "baseline_brier": sum((baseline - row["label"]) ** 2 for row in rows) / n,
        "accuracy": correct / n,
        "log_loss": log_loss / n,
    }


def fit_cfb_model(games: list[dict[str, Any]], current_season: int) -> dict[str, Any]:
    cleaned = _clean_completed_games(games)
    train_end = current_season - 3
    holdout_start = current_season - 2
    train = [row for row in cleaned if row["season"] <= train_end]
    holdout = [row for row in cleaned if holdout_start <= row["season"] < current_season]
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

    train_home_rate = sum(row["label"] for row in train) / len(train)
    parameters = _fit(train)
    metrics = _metrics(holdout, parameters, train_home_rate)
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
        "train_first_season": min((row["season"] for row in train), default=None),
        "train_last_season": max((row["season"] for row in train), default=None),
        "holdout_first_season": min((row["season"] for row in holdout), default=None),
        "holdout_last_season": max((row["season"] for row in holdout), default=None),
    }


def predict_upcoming_cfb(games: list[dict[str, Any]], model: dict[str, Any], current_season: int) -> list[dict[str, Any]]:
    if not model.get("validated") or not model.get("parameters"):
        return []

    beta0, beta_elo, beta_home = model["parameters"]
    completed = [g for g in games if g.get("completed")]
    completed.sort(key=lambda g: _parse_datetime(g.get("start_date")) or datetime.min.replace(tzinfo=timezone.utc))

    predictions = []
    for game in games:
        if game.get("completed"):
            continue
        try:
            season = int(game.get("season"))
        except (TypeError, ValueError):
            continue
        if season != current_season:
            continue
        home_team = str(game.get("home_team") or "").strip()
        away_team = str(game.get("away_team") or "").strip()
        if not home_team or not away_team:
            continue

        home_elo = _number(game.get("home_pregame_elo"))
        away_elo = _number(game.get("away_pregame_elo"))
        # If the provider omits a pregame Elo, use only completed games that
        # finished before this fixture. Later results must never leak backward.
        target_time = _parse_datetime(game.get("start_date"))
        ratings: dict[str, float] = {}
        if target_time is not None and (home_elo is None or away_elo is None):
            for prior in completed:
                prior_time = _parse_datetime(prior.get("start_date"))
                if prior_time is None or prior_time >= target_time:
                    continue
                prior_home = str(prior.get("home_team") or "").strip().lower()
                prior_away = str(prior.get("away_team") or "").strip().lower()
                prior_home_elo = _number(prior.get("home_postgame_elo"))
                prior_away_elo = _number(prior.get("away_postgame_elo"))
                if prior_home_elo is not None:
                    ratings[prior_home] = prior_home_elo
                if prior_away_elo is not None:
                    ratings[prior_away] = prior_away_elo
        if home_elo is None:
            home_elo = ratings.get(home_team.lower())
        if away_elo is None:
            away_elo = ratings.get(away_team.lower())
        if home_elo is None or away_elo is None:
            continue

        x1, x2 = _feature(home_elo, away_elo, bool(game.get("neutral_site")))
        home_probability = _sigmoid(beta0 + beta_elo * x1 + beta_home * x2)
        predictions.append({
            "game_id": int(game["game_id"]),
            "season": season,
            "week": game.get("week"),
            "start_date": game.get("start_date"),
            "home_team": home_team,
            "away_team": away_team,
            "neutral_site": bool(game.get("neutral_site")),
            "home_win_probability": home_probability,
            "away_win_probability": 1.0 - home_probability,
            "model_version": model["model_version"],
            "training_games": model["train_games"],
            "holdout_games": model["holdout_games"],
            "holdout_brier": model["holdout_brier"],
            "baseline_brier": model["baseline_brier"],
            "holdout_accuracy": model["holdout_accuracy"],
            "validation_status": "validated",
        })
    return predictions
