# NFL model and data provenance

## Data source

The NFL model uses the nflverse schedules release:

- Source catalog: https://nflverse.com/data.html
- Schedule release: https://github.com/nflverse/nflverse-data/releases/tag/schedules
- Data maintainer: Lee Sharpe / nflverse project.

The schedule release includes historical NFL schedules/results from 1999 onward, with kickoff date, game type, week, home/away teams, final scores and neutral-site indicator. The source release timestamp is checked every 30 minutes. When it changes, the agent downloads the compressed `games.csv.gz` file and refreshes the database.

The app uses only:
- Game identifier and season
- Game type and week
- Gameday
- Home and away team abbreviations
- Final scores
- Neutral-site flag

It does **not** ingest the release's Vegas odds columns, FTN charting, player data, team logos, photos, audio or broadcast footage.

The nflverse data catalogue says most nflverse-data releases are licensed CC BY 4.0. FTN datasets are a separate CC BY-SA 4.0 exception and are not used. Attribution is displayed as “Data provided by nflverse; schedule data maintained by Lee Sharpe.” Review the source catalogue and exact release license again before any new dataset is added.

## Model

The current model version is `nfl-elo-logistic-v1`.

- Initial team Elo: 1500.
- Home advantage: 55 Elo points; zero for neutral-site games.
- K-factor: 20.
- Margin-of-victory multiplier: log of scoring margin, adjusted for rating difference.
- Offseason regression: 75% retention toward 1500.
- Logistic calibration uses pregame Elo difference and a home/neutral indicator.

**Same-day leakage protection:** games on the same calendar day all use the ratings that existed before that date. Results are applied only after all games for that day have had their pregame features calculated. This prevents an earlier game result from affecting another game's same-day pregame rating.

## Validation and publication rules

The model uses a chronological split:
- Training: completed games through current season minus three.
- Holdout: the two most recent completed seasons.
- Minimum training sample: 500 games.
- Minimum holdout sample: 200 games.
- Baseline: historical training-set home-win rate.
- Publication: holdout Brier score must improve on the baseline by at least 0.003.

Probabilities are published only if the gate passes. Otherwise the app says the model is warming up or research-only and shows no model forecast percentages.

Current smoke-test result (1 January 2027):
- 7,548 games stored.
- 6,692 training games.
- 569 holdout games.
- Model Brier: 0.21887.
- Historical-rate baseline Brier: 0.24891.
- Holdout accuracy: 66.6%.
- 31 future game predictions created.

These metrics describe one historical holdout split, not guaranteed future performance or a proven edge. They can change when the upstream schedule/results release changes and the model is re-run.

## Known limitations

This first version does not use injuries, practice participation, quarterback/player availability, depth charts, coaching changes, roster transactions, weather or player-level statistics. It is a simple Elo baseline, not a comprehensive AI model. It should be treated as an experiment until there is a longer prospective record and additional season-by-season calibration tests.
