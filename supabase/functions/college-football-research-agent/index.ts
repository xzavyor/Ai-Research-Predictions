import { createClient } from "npm:@supabase/supabase-js@2";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL") ?? "";
const SERVICE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? Deno.env.get("SUPABASE_SECRET_KEY") ?? "";
const CFBD_API_KEY = Deno.env.get("CFBD_API_KEY") ?? "";
const CFBD_BASE = "https://api.collegefootballdata.com";
const MODEL_VERSION = "cfbd-elo-logistic-v2";
const MIN_TRAIN_GAMES = 500;
const MIN_HOLDOUT_GAMES = 200;
const MIN_BRIER_IMPROVEMENT = 0.005;

const admin = createClient(SUPABASE_URL, SERVICE_KEY, {
  auth: { persistSession: false, autoRefreshToken: false },
});

type GameRow = Record<string, unknown>;
type PreparedGame = { season: number; x1: number; x2: number; label: number };
type ModelResult = {
  status: "warming_up" | "validated" | "research_only";
  validated: boolean;
  parameters: [number, number, number] | null;
  train_games: number;
  holdout_games: number;
  holdout_brier: number | null;
  baseline_brier: number | null;
  holdout_accuracy: number | null;
  holdout_log_loss: number | null;
  train_first_season: number | null;
  train_last_season: number | null;
  holdout_first_season: number | null;
  holdout_last_season: number | null;
};

function numberOrNull(value: unknown): number | null {
  if (value === null || value === undefined || value === "") return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function parseDate(value: unknown): string | null {
  if (typeof value !== "string" || !value.trim()) return null;
  const date = new Date(value);
  return Number.isFinite(date.getTime()) ? date.toISOString() : null;
}

function currentSeasonForDate(date = new Date()): number {
  const year = date.getUTCFullYear();
  return date.getUTCMonth() < 2 ? year - 1 : year;
}

async function getSeasonGames(season: number): Promise<GameRow[]> {
  const url = new URL(CFBD_BASE + "/games");
  url.searchParams.set("year", String(season));
  url.searchParams.set("seasonType", "both");
  url.searchParams.set("classification", "fbs");
  const response = await fetch(url, {
    headers: {
      "Authorization": "Bearer " + CFBD_API_KEY,
      "Accept": "application/json",
      "User-Agent": "AIResearchPredictions/1.0",
    },
    signal: AbortSignal.timeout(25000),
  });
  if (response.status === 401 || response.status === 403) {
    throw new Error("CollegeFootballData rejected CFBD_API_KEY. Verify the key in Supabase Edge Function Secrets.");
  }
  if (response.status === 429) {
    throw new Error("CollegeFootballData monthly quota or rate limit was reached. The worker will retry on its next scheduled run.");
  }
  if (!response.ok) throw new Error("CollegeFootballData returned HTTP " + response.status);
  const payload = await response.json();
  if (!Array.isArray(payload)) throw new Error("CollegeFootballData returned an unexpected games response.");
  return payload.filter((item) => item && typeof item === "object") as GameRow[];
}

function normalizeGame(raw: GameRow, updatedAt: string): Record<string, unknown> | null {
  const id = numberOrNull(raw.id);
  const season = numberOrNull(raw.season);
  const home = typeof raw.homeTeam === "string" ? raw.homeTeam.trim() : "";
  const away = typeof raw.awayTeam === "string" ? raw.awayTeam.trim() : "";
  if (id === null || season === null || !home || !away) return null;
  return {
    game_id: Math.trunc(id),
    season: Math.trunc(season),
    week: numberOrNull(raw.week),
    season_type: typeof raw.seasonType === "string" ? raw.seasonType : null,
    start_date: parseDate(raw.startDate),
    completed: raw.completed === true,
    neutral_site: raw.neutralSite === true,
    home_team: home.slice(0, 160),
    away_team: away.slice(0, 160),
    home_conference: typeof raw.homeConference === "string" ? raw.homeConference.slice(0, 120) : null,
    away_conference: typeof raw.awayConference === "string" ? raw.awayConference.slice(0, 120) : null,
    home_points: numberOrNull(raw.homePoints),
    away_points: numberOrNull(raw.awayPoints),
    home_pregame_elo: numberOrNull(raw.homePregameElo),
    away_pregame_elo: numberOrNull(raw.awayPregameElo),
    home_postgame_elo: numberOrNull(raw.homePostgameElo),
    away_postgame_elo: numberOrNull(raw.awayPostgameElo),
    updated_at: updatedAt,
  };
}

function sigmoid(value: number): number {
  const bounded = Math.max(-30, Math.min(30, value));
  return 1 / (1 + Math.exp(-bounded));
}

function featurePair(homeElo: number, awayElo: number, neutral: boolean): [number, number] {
  return [
    Math.max(-3, Math.min(3, (homeElo - awayElo) / 400)),
    neutral ? 0 : 1,
  ];
}

function prepareCompletedGames(games: Record<string, unknown>[]): PreparedGame[] {
  const prepared: PreparedGame[] = [];
  for (const game of games) {
    if (game.completed !== true) continue;
    const homeElo = numberOrNull(game.home_pregame_elo);
    const awayElo = numberOrNull(game.away_pregame_elo);
    const homePoints = numberOrNull(game.home_points);
    const awayPoints = numberOrNull(game.away_points);
    const season = numberOrNull(game.season);
    if (homeElo === null || awayElo === null || homePoints === null || awayPoints === null ||
        season === null || homePoints === awayPoints) continue;
    const [x1, x2] = featurePair(homeElo, awayElo, game.neutral_site === true);
    prepared.push({
      season: Math.trunc(season),
      x1,
      x2,
      label: homePoints > awayPoints ? 1 : 0,
    });
  }
  return prepared;
}

function fitParameters(train: PreparedGame[], epochs = 1800): [number, number, number] {
  let beta0 = 0;
  let betaElo = Math.log(10);
  let betaHome = 0.3;
  const sampleCount = Math.max(1, train.length);
  const learningRate = 0.06;
  const regularization = 0.0005;

  for (let epoch = 0; epoch < epochs; epoch++) {
    let gradient0 = 0;
    let gradientElo = 0;
    let gradientHome = 0;
    for (const row of train) {
      const probability = sigmoid(beta0 + betaElo * row.x1 + betaHome * row.x2);
      const error = probability - row.label;
      gradient0 += error;
      gradientElo += error * row.x1;
      gradientHome += error * row.x2;
    }
    beta0 -= learningRate * gradient0 / sampleCount;
    betaElo -= learningRate * (gradientElo / sampleCount + regularization * betaElo);
    betaHome -= learningRate * (gradientHome / sampleCount + regularization * betaHome);
    beta0 = Math.max(-3, Math.min(3, beta0));
    betaElo = Math.max(0.05, Math.min(8, betaElo));
    betaHome = Math.max(-1.5, Math.min(1.5, betaHome));
  }
  return [beta0, betaElo, betaHome];
}

function evaluate(
  rows: PreparedGame[],
  parameters: [number, number, number],
  baselineProbability: number,
) {
  if (!rows.length) return { brier: 1, baselineBrier: 1, accuracy: 0, logLoss: 20 };
  const [beta0, betaElo, betaHome] = parameters;
  let brier = 0;
  let baselineBrier = 0;
  let accuracy = 0;
  let logLoss = 0;
  for (const row of rows) {
    const probability = sigmoid(beta0 + betaElo * row.x1 + betaHome * row.x2);
    const safeProbability = Math.max(1e-9, Math.min(1 - 1e-9, probability));
    brier += (probability - row.label) ** 2;
    baselineBrier += (baselineProbability - row.label) ** 2;
    accuracy += Number((probability >= 0.5) === (row.label >= 0.5));
    logLoss -= row.label * Math.log(safeProbability) + (1 - row.label) * Math.log(1 - safeProbability);
  }
  return {
    brier: brier / rows.length,
    baselineBrier: baselineBrier / rows.length,
    accuracy: accuracy / rows.length,
    logLoss: logLoss / rows.length,
  };
}

function buildModel(games: Record<string, unknown>[], currentSeason: number): ModelResult {
  const prepared = prepareCompletedGames(games);
  const trainEnd = currentSeason - 3;
  const holdoutStart = currentSeason - 2;
  const train = prepared.filter((row) => row.season <= trainEnd);
  const holdout = prepared.filter((row) => row.season >= holdoutStart && row.season < currentSeason);

  if (train.length < MIN_TRAIN_GAMES || holdout.length < MIN_HOLDOUT_GAMES) {
    return {
      status: "warming_up",
      validated: false,
      parameters: null,
      train_games: train.length,
      holdout_games: holdout.length,
      holdout_brier: null,
      baseline_brier: null,
      holdout_accuracy: null,
      holdout_log_loss: null,
      train_first_season: train.length ? Math.min(...train.map((row) => row.season)) : null,
      train_last_season: train.length ? Math.max(...train.map((row) => row.season)) : null,
      holdout_first_season: holdout.length ? Math.min(...holdout.map((row) => row.season)) : null,
      holdout_last_season: holdout.length ? Math.max(...holdout.map((row) => row.season)) : null,
    };
  }

  const trainingHomeRate = train.reduce((sum, row) => sum + row.label, 0) / train.length;
  const parameters = fitParameters(train);
  const metrics = evaluate(holdout, parameters, trainingHomeRate);
  const validated = metrics.brier <= metrics.baselineBrier - MIN_BRIER_IMPROVEMENT;
  return {
    status: validated ? "validated" : "research_only",
    validated,
    parameters,
    train_games: train.length,
    holdout_games: holdout.length,
    holdout_brier: metrics.brier,
    baseline_brier: metrics.baselineBrier,
    holdout_accuracy: metrics.accuracy,
    holdout_log_loss: metrics.logLoss,
    train_first_season: Math.min(...train.map((row) => row.season)),
    train_last_season: Math.max(...train.map((row) => row.season)),
    holdout_first_season: Math.min(...holdout.map((row) => row.season)),
    holdout_last_season: Math.max(...holdout.map((row) => row.season)),
  };
}

function buildTeamRatings(games: Record<string, unknown>[]) {
  const ratings = new Map<string, Array<{ rating: number; date: string }>>();
  const completed = games.filter((game) => game.completed === true)
    .sort((a, b) => new Date(String(a.start_date ?? "")).getTime() - new Date(String(b.start_date ?? "")).getTime());
  for (const game of completed) {
    const date = String(game.start_date ?? "");
    const home = String(game.home_team ?? "").trim().toLowerCase();
    const away = String(game.away_team ?? "").trim().toLowerCase();
    const homeElo = numberOrNull(game.home_postgame_elo);
    const awayElo = numberOrNull(game.away_postgame_elo);
    if (home && homeElo !== null) ratings.set(home, [...(ratings.get(home) ?? []), { rating: homeElo, date }]);
    if (away && awayElo !== null) ratings.set(away, [...(ratings.get(away) ?? []), { rating: awayElo, date }]);
  }
  return ratings;
}

function buildUpcomingPredictions(
  games: Record<string, unknown>[],
  model: ModelResult,
  currentSeason: number,
  generatedAt: string,
) {
  if (!model.validated || !model.parameters) return [];
  const [beta0, betaElo, betaHome] = model.parameters;
  const latestRatings = buildTeamRatings(games);
  const now = Date.now();
  const results: Record<string, unknown>[] = [];
  for (const game of games) {
    if (game.completed === true || Number(game.season) !== currentSeason) continue;
    const gameDate = parseDate(game.start_date);
    if (!gameDate || new Date(gameDate).getTime() <= now) continue;
    const homeTeam = String(game.home_team ?? "").trim();
    const awayTeam = String(game.away_team ?? "").trim();
    if (!homeTeam || !awayTeam) continue;
    const targetTime = new Date(gameDate).getTime();
    const latestBefore = (team: string): number | null => {
      const history = latestRatings.get(team.toLowerCase()) ?? [];
      for (let index = history.length - 1; index >= 0; index -= 1) {
        const observedTime = new Date(history[index].date).getTime();
        if (Number.isFinite(observedTime) && observedTime < targetTime) return history[index].rating;
      }
      return null;
    };
    const homeRating = numberOrNull(game.home_pregame_elo) ?? latestBefore(homeTeam);
    const awayRating = numberOrNull(game.away_pregame_elo) ?? latestBefore(awayTeam);
    if (homeRating === null || awayRating === null) continue;
    const [x1, x2] = featurePair(homeRating, awayRating, game.neutral_site === true);
    const homeProbability = Math.max(0.01, Math.min(0.99, sigmoid(beta0 + betaElo * x1 + betaHome * x2)));
    results.push({
      game_id: Number(game.game_id),
      season: currentSeason,
      week: numberOrNull(game.week),
      start_date: gameDate,
      home_team: homeTeam,
      away_team: awayTeam,
      neutral_site: game.neutral_site === true,
      home_win_probability: Number(homeProbability.toFixed(6)),
      away_win_probability: Number((1 - homeProbability).toFixed(6)),
      model_version: MODEL_VERSION,
      training_games: model.train_games,
      holdout_games: model.holdout_games,
      holdout_brier: Number(model.holdout_brier?.toFixed(7)),
      baseline_brier: Number(model.baseline_brier?.toFixed(7)),
      holdout_accuracy: Number(model.holdout_accuracy?.toFixed(6)),
      validation_status: "validated",
      generated_at: generatedAt,
    });
  }
  return results;
}

async function loadAllGames() {
  const all: Record<string, unknown>[] = [];
  for (let offset = 0; offset < 15000; offset += 1000) {
    const { data, error } = await admin.from("agent_cfb_games")
      .select("*")
      .order("season", { ascending: true })
      .order("game_id", { ascending: true })
      .range(offset, offset + 999);
    if (error) throw error;
    const rows = data ?? [];
    all.push(...rows);
    if (rows.length < 1000) break;
  }
  return all;
}

async function updateCfbStatus(patch: Record<string, unknown>) {
  const timestamp = new Date().toISOString();
  await admin.from("agent_cfb_model_status").upsert({
    id: 1,
    updated_at: timestamp,
    ...patch,
  }, { onConflict: "id" });
  await admin.from("agent_status").upsert({
    id: 1,
    cfbd_status: patch.status ?? "unknown",
    cfbd_error: patch.last_error ?? null,
    last_cfbd_refresh_at: patch.last_sync_at ?? timestamp,
    cfbd_games_count: patch.games_stored ?? 0,
    updated_at: timestamp,
  }, { onConflict: "id" });
}

async function run(request: Request) {
  if (request.method !== "POST") {
    return new Response(JSON.stringify({ ok: false, error: "POST required" }), {
      status: 405, headers: { "Content-Type": "application/json" },
    });
  }
  if (!SUPABASE_URL || !SERVICE_KEY) {
    return new Response(JSON.stringify({ ok: false, error: "Supabase service environment is unavailable" }), {
      status: 500, headers: { "Content-Type": "application/json" },
    });
  }
  const suppliedToken = request.headers.get("x-agent-token") ?? "";
  const { data: authorized, error: authError } = await admin.rpc("verify_sports_agent_token", {
    p_token: suppliedToken,
  });
  if (authError || authorized !== true) {
    return new Response(JSON.stringify({ ok: false, error: "Unauthorized" }), {
      status: 401, headers: { "Content-Type": "application/json" },
    });
  }

  if (!CFBD_API_KEY) {
    await updateCfbStatus({
      status: "needs_cfbd_api_key",
      last_error: "Create a free CollegeFootballData API key and add it as CFBD_API_KEY in Supabase Edge Function Secrets. No external request was made.",
      games_stored: 0,
    });
    return new Response(JSON.stringify({
      ok: true,
      status: "needs_cfbd_api_key",
      message: "The college-football model worker is installed and scheduled but has no API key yet.",
    }), { headers: { "Content-Type": "application/json" } });
  }

  const { data: claimed, error: claimError } = await admin.rpc("claim_college_football_agent_run", {
    p_min_interval_seconds: 6900,
  });
  if (claimError) throw claimError;
  if (claimed !== true) {
    return new Response(JSON.stringify({ ok: true, skipped: "recent CFB run already claimed" }), {
      headers: { "Content-Type": "application/json" },
    });
  }

  const currentSeason = currentSeasonForDate();
  const startSeason = currentSeason - 10;
  const { data: nextBackfillValue, error: stateError } = await admin.rpc("get_college_football_backfill_season");
  if (stateError) throw stateError;
  const nextBackfill = Number(nextBackfillValue);
  const isBackfilling = Number.isFinite(nextBackfill) && nextBackfill >= startSeason && nextBackfill < currentSeason;
  const seasonToFetch = isBackfilling ? nextBackfill : currentSeason;
  const startedAt = new Date().toISOString();
  const { data: runRow, error: logInsertError } = await admin.from("agent_run_log")
    .insert({ status: "cfbd_running", started_at: startedAt })
    .select("id").single();
  if (logInsertError) throw logInsertError;

  const rawGames = await getSeasonGames(seasonToFetch);
  const normalized = rawGames
    .map((game) => normalizeGame(game, startedAt))
    .filter((game): game is Record<string, unknown> => game !== null);

  for (let offset = 0; offset < normalized.length; offset += 100) {
    const batch = normalized.slice(offset, offset + 100);
    const { error } = await admin.from("agent_cfb_games").upsert(batch, { onConflict: "game_id" });
    if (error) throw error;
  }

  if (isBackfilling) {
    const { data, error } = await admin.rpc("set_college_football_backfill_season", {
      p_next_season: seasonToFetch - 1,
    });
    if (error || data !== true) throw error ?? new Error("Could not update the historical backfill cursor.");
  }

  const allGames = await loadAllGames();
  const model = buildModel(allGames, currentSeason);
  const generatedAt = new Date().toISOString();
  const predictions = buildUpcomingPredictions(allGames, model, currentSeason, generatedAt);

  if (model.validated && predictions.length) {
    const { error: deleteError } = await admin.from("agent_cfb_predictions")
      .delete()
      .eq("season", currentSeason);
    if (deleteError) throw deleteError;
    for (let offset = 0; offset < predictions.length; offset += 100) {
      const { error } = await admin.from("agent_cfb_predictions").upsert(
        predictions.slice(offset, offset + 100),
        { onConflict: "game_id" },
      );
      if (error) throw error;
    }
  } else {
    await admin.from("agent_cfb_predictions").delete().eq("season", currentSeason);
  }

  const finishedAt = new Date().toISOString();
  const modelStatus = model.status;
  const backfillStillRunning = isBackfilling && seasonToFetch - 1 >= startSeason;
  const status = backfillStillRunning ? "backfilling_historical_seasons" : modelStatus;
  const { error: modelStatusError } = await admin.from("agent_cfb_model_status").upsert({
    id: 1,
    status,
    last_sync_at: finishedAt,
    latest_season: currentSeason,
    backfill_next_season: backfillStillRunning ? seasonToFetch - 1 : null,
    games_stored: allGames.length,
    training_games: model.train_games,
    holdout_games: model.holdout_games,
    holdout_brier: model.holdout_brier,
    baseline_brier: model.baseline_brier,
    holdout_accuracy: model.holdout_accuracy,
    predictions_count: predictions.length,
    model_version: MODEL_VERSION,
    last_error: null,
    updated_at: finishedAt,
  }, { onConflict: "id" });
  if (modelStatusError) throw modelStatusError;

  const { error: statusError } = await admin.from("agent_status").upsert({
    id: 1,
    cfbd_status: status,
    last_cfbd_refresh_at: finishedAt,
    cfbd_games_count: allGames.length,
    cfbd_error: null,
    updated_at: finishedAt,
  }, { onConflict: "id" });
  if (statusError) throw statusError;

  const { error: runError } = await admin.from("agent_run_log").update({
    completed_at: finishedAt,
    status: status,
    cfbd_games_seen: normalized.length,
    cfbd_season_pulled: seasonToFetch,
    cfbd_error: null,
  }).eq("id", runRow.id);
  if (runError) throw runError;

  return new Response(JSON.stringify({
    ok: true,
    status,
    current_season: currentSeason,
    season_pulled: seasonToFetch,
    backfill: isBackfilling,
    new_game_rows: normalized.length,
    total_games_loaded: allGames.length,
    training_games: model.train_games,
    holdout_games: model.holdout_games,
    holdout_brier: model.holdout_brier,
    baseline_brier: model.baseline_brier,
    holdout_accuracy: model.holdout_accuracy,
    model_validated: model.validated,
    predictions_created: predictions.length,
    updated_at: finishedAt,
  }), { headers: { "Content-Type": "application/json" } });
}

Deno.serve(async (request: Request) => {
  try {
    return await run(request);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown CFBD agent error";
    const timestamp = new Date().toISOString();
    try {
      await admin.from("agent_cfb_model_status").upsert({
        id: 1,
        status: "error",
        last_error: message.slice(0, 1200),
        updated_at: timestamp,
      }, { onConflict: "id" });
      await admin.from("agent_status").upsert({
        id: 1,
        cfbd_status: "error",
        cfbd_error: message.slice(0, 1200),
        updated_at: timestamp,
      }, { onConflict: "id" });
    } catch { /* preserve original failure */ }
    return new Response(JSON.stringify({ ok: false, error: message }), {
      status: 500, headers: { "Content-Type": "application/json" },
    });
  }
});
