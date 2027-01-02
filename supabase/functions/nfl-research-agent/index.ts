import { createClient } from "npm:@supabase/supabase-js@2";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL") ?? "";
const SERVICE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? Deno.env.get("SUPABASE_SECRET_KEY") ?? "";
const ADMIN = createClient(SUPABASE_URL, SERVICE_KEY, {
  auth: { persistSession: false, autoRefreshToken: false },
});
const SOURCE_URL = "https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv.gz";
const SOURCE_TIMESTAMP_URL = "https://github.com/nflverse/nflverse-data/releases/download/schedules/timestamp.txt";
const MODEL_VERSION = "nfl-elo-logistic-v2";
const INITIAL_ELO = 1500;
const HOME_ADVANTAGE = 55;
const K_FACTOR = 20;
const OFFSEASON_REGRESSION = 0.75;
const MIN_TRAIN_GAMES = 500;
const MIN_HOLDOUT_GAMES = 200;
const MIN_BRIER_IMPROVEMENT = 0.003;

type Game = {
  game_id: string;
  season: number;
  game_type: string;
  week: number | null;
  gameday: string;
  away_team: string;
  home_team: string;
  away_score: number | null;
  home_score: number | null;
  neutral_site: boolean;
  completed: boolean;
};

type FeatureRow = Game & {
  x_elo: number;
  x_home: number;
  home_rating: number;
  away_rating: number;
  label?: number;
};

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

function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;
  const input = text.replace(/^\uFEFF/, "");
  for (let i = 0; i < input.length; i++) {
    const ch = input[i];
    if (quoted) {
      if (ch === '"') {
        if (input[i + 1] === '"') {
          field += '"';
          i++;
        } else {
          quoted = false;
        }
      } else {
        field += ch;
      }
    } else if (ch === '"') {
      quoted = true;
    } else if (ch === ",") {
      row.push(field);
      field = "";
    } else if (ch === "\n") {
      row.push(field.replace(/\r$/, ""));
      if (row.some((cell) => cell.length > 0)) rows.push(row);
      row = [];
      field = "";
    } else {
      field += ch;
    }
  }
  if (field.length || row.length) {
    row.push(field.replace(/\r$/, ""));
    if (row.some((cell) => cell.length > 0)) rows.push(row);
  }
  return rows;
}

function numeric(value: unknown): number | null {
  if (value === null || value === undefined || String(value).trim() === "") return null;
  const result = Number(value);
  return Number.isFinite(result) ? result : null;
}

function currentSeason(date = new Date()): number {
  const year = date.getUTCFullYear();
  return date.getUTCMonth() < 2 ? year - 1 : year;
}

function parseGames(csv: string, seasonFloor: number | null): Game[] {
  const rows = parseCsv(csv);
  if (rows.length < 2) throw new Error("nflverse returned an empty schedule file.");
  const headers = rows[0].map((item) => item.trim().toLowerCase());
  const index = new Map(headers.map((key, i) => [key, i]));
  const required = ["game_id", "season", "game_type", "week", "gameday", "away_team", "home_team", "away_score", "home_score", "location"];
  for (const key of required) {
    if (!index.has(key)) throw new Error("nflverse schedule schema is missing required column: " + key);
  }
  const cell = (row: string[], key: string) => row[index.get(key)!] ?? "";
  const supportedTypes = new Set(["REG", "WC", "DIV", "CON", "SB"]);
  const games: Game[] = [];
  const seen = new Set<string>();
  for (const row of rows.slice(1)) {
    const gameId = cell(row, "game_id").trim();
    const season = numeric(cell(row, "season"));
    const gameType = cell(row, "game_type").trim().toUpperCase();
    const homeTeam = cell(row, "home_team").trim();
    const awayTeam = cell(row, "away_team").trim();
    const gameday = cell(row, "gameday").trim().slice(0, 10);
    if (!gameId || season === null || !supportedTypes.has(gameType) || !homeTeam || !awayTeam || !gameday) continue;
    if (seasonFloor !== null && season < seasonFloor) continue;
    if (seen.has(gameId)) continue;
    seen.add(gameId);
    const homeScore = numeric(cell(row, "home_score"));
    const awayScore = numeric(cell(row, "away_score"));
    const location = cell(row, "location").trim().toLowerCase();
    games.push({
      game_id: gameId.slice(0, 80),
      season: Math.trunc(season),
      game_type: gameType,
      week: numeric(cell(row, "week")),
      gameday,
      home_team: homeTeam.slice(0, 80),
      away_team: awayTeam.slice(0, 80),
      home_score: homeScore === null ? null : Math.trunc(homeScore),
      away_score: awayScore === null ? null : Math.trunc(awayScore),
      neutral_site: location === "neutral",
      completed: homeScore !== null && awayScore !== null && homeScore !== awayScore,
    });
  }
  games.sort((a, b) =>
    a.gameday.localeCompare(b.gameday) ||
    a.season - b.season ||
    a.game_id.localeCompare(b.game_id)
  );
  return games;
}

function sigmoid(value: number): number {
  return 1 / (1 + Math.exp(-Math.max(-30, Math.min(30, value))));
}

function buildFeatures(games: Game[]): { rows: FeatureRow[]; ratings: Map<string, number> } {
  const ratings = new Map<string, number>();
  const rows: FeatureRow[] = [];
  const byDate = new Map<string, Game[]>();
  for (const game of games) {
    const key = game.gameday || "";
    const existing = byDate.get(key) ?? [];
    existing.push(game);
    byDate.set(key, existing);
  }

  let seasonNow: number | null = null;
  for (const gameday of Array.from(byDate.keys()).sort()) {
    const dayGames = byDate.get(gameday) ?? [];
    const daySeasons = Array.from(new Set(dayGames.map((game) => game.season))).sort((a, b) => a - b);
    const season = daySeasons[0] ?? seasonNow;
    if (season !== null && seasonNow !== null && season !== seasonNow) {
      for (const [team, rating] of ratings.entries()) {
        ratings.set(team, INITIAL_ELO + OFFSEASON_REGRESSION * (rating - INITIAL_ELO));
      }
    }
    if (season !== null) seasonNow = season;

    // All games on the same calendar date use the same pre-date ratings.
    // Apply the full day's results only after every feature row is computed.
    const dayUpdates: Array<{ home: string; away: string; homeAfter: number; awayAfter: number }> = [];
    for (const game of dayGames) {
      const homeRating = ratings.get(game.home_team) ?? INITIAL_ELO;
      const awayRating = ratings.get(game.away_team) ?? INITIAL_ELO;
      const row: FeatureRow = {
        ...game,
        x_elo: Math.max(-4, Math.min(4, (homeRating - awayRating) / 400)),
        x_home: game.neutral_site ? 0 : 1,
        home_rating: homeRating,
        away_rating: awayRating,
      };
      if (game.completed && game.home_score !== null && game.away_score !== null) {
        row.label = game.home_score > game.away_score ? 1 : 0;
      }
      rows.push(row);

      if (!game.completed || game.home_score === null || game.away_score === null) continue;
      const margin = game.home_score - game.away_score;
      const actual = margin > 0 ? 1 : 0;
      const eloDifference = homeRating + (game.neutral_site ? 0 : HOME_ADVANTAGE) - awayRating;
      const expected = 1 / (1 + Math.pow(10, -eloDifference / 400));
      const movMultiplier = Math.log(Math.abs(margin) + 1) * (
        2.2 / (2.2 + 0.001 * Math.abs(homeRating - awayRating))
      );
      const update = K_FACTOR * movMultiplier * (actual - expected);
      dayUpdates.push({
        home: game.home_team,
        away: game.away_team,
        homeAfter: homeRating + update,
        awayAfter: awayRating - update,
      });
    }
    for (const update of dayUpdates) {
      ratings.set(update.home, update.homeAfter);
      ratings.set(update.away, update.awayAfter);
    }
  }
  return { rows, ratings };
}

function fitParameters(train: FeatureRow[]): [number, number, number] {
  let beta0 = 0;
  let betaElo = Math.log(10);
  let betaHome = 0.25;
  const n = train.length;
  for (let epoch = 0; epoch < 1600; epoch++) {
    let gradient0 = 0;
    let gradientElo = 0;
    let gradientHome = 0;
    for (const row of train) {
      const p = sigmoid(beta0 + betaElo * row.x_elo + betaHome * row.x_home);
      const error = p - (row.label ?? 0);
      gradient0 += error;
      gradientElo += error * row.x_elo;
      gradientHome += error * row.x_home;
    }
    beta0 -= 0.05 * gradient0 / n;
    betaElo -= 0.05 * (gradientElo / n + 0.0005 * betaElo);
    betaHome -= 0.05 * (gradientHome / n + 0.0005 * betaHome);
    beta0 = Math.max(-3, Math.min(3, beta0));
    betaElo = Math.max(0.05, Math.min(8, betaElo));
    betaHome = Math.max(-1.5, Math.min(1.5, betaHome));
  }
  return [beta0, betaElo, betaHome];
}

function evaluate(rows: FeatureRow[], parameters: [number, number, number], baseline: number) {
  const [beta0, betaElo, betaHome] = parameters;
  let brier = 0;
  let baselineBrier = 0;
  let accuracy = 0;
  let logLoss = 0;
  for (const row of rows) {
    const p = sigmoid(beta0 + betaElo * row.x_elo + betaHome * row.x_home);
    const y = row.label ?? 0;
    const safeP = Math.max(1e-9, Math.min(1 - 1e-9, p));
    brier += (p - y) ** 2;
    baselineBrier += (baseline - y) ** 2;
    accuracy += Number((p >= 0.5) === (y >= 0.5));
    logLoss -= y * Math.log(safeP) + (1 - y) * Math.log(1 - safeP);
  }
  const n = rows.length;
  return { brier: brier / n, baselineBrier: baselineBrier / n, accuracy: accuracy / n, logLoss: logLoss / n };
}

function buildModel(rows: FeatureRow[], season: number): ModelResult {
  const completed = rows.filter((row) => row.completed && row.label !== undefined);
  const train = completed.filter((row) => row.season <= season - 3);
  const holdout = completed.filter((row) => row.season >= season - 2 && row.season < season);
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
  const baseline = train.reduce((sum, row) => sum + (row.label ?? 0), 0) / train.length;
  const parameters = fitParameters(train);
  const metrics = evaluate(holdout, parameters, baseline);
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

function currentNFLSeason(date = new Date()): number {
  const year = date.getUTCFullYear();
  return date.getUTCMonth() < 2 ? year - 1 : year;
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
  const token = request.headers.get("x-agent-token") ?? "";
  const { data: authorized, error: authError } = await ADMIN.rpc("verify_sports_agent_token", {
    p_token: token,
  });
  if (authError || authorized !== true) {
    return new Response(JSON.stringify({ ok: false, error: "Unauthorized" }), {
      status: 401, headers: { "Content-Type": "application/json" },
    });
  }
  const { data: claimed, error: claimError } = await ADMIN.rpc("claim_nfl_agent_run", {
    p_min_interval_seconds: 1200,
  });
  if (claimError) throw claimError;
  if (claimed !== true) {
    return new Response(JSON.stringify({ ok: true, skipped: "recent NFL run already claimed" }), {
      headers: { "Content-Type": "application/json" },
    });
  }

  const { data: priorRows, error: priorError } = await ADMIN.from("agent_nfl_model_status")
    .select("source_updated_at")
    .eq("id", 1)
    .limit(1);
  if (priorError) throw priorError;
  const priorSourceTimestamp = String(priorRows?.[0]?.source_updated_at ?? "");

  const timestampResponse = await fetch(SOURCE_TIMESTAMP_URL, {
    headers: { "Accept": "text/plain", "User-Agent": "AIResearchPredictions/1.0 (attribution: nflverse)" },
    signal: AbortSignal.timeout(12000),
  });
  if (!timestampResponse.ok) throw new Error("nflverse schedule timestamp returned HTTP " + timestampResponse.status);
  const sourceTimestamp = (await timestampResponse.text()).trim();
  if (!sourceTimestamp) throw new Error("nflverse schedule timestamp was blank.");

  const now = new Date().toISOString();
  if (sourceTimestamp === priorSourceTimestamp) {
    const { data: currentGames } = await ADMIN.from("agent_nfl_model_status")
      .select("status,games_stored,training_games,holdout_games,predictions_count")
      .eq("id", 1)
      .limit(1);
    await ADMIN.from("agent_nfl_model_status").update({
      last_sync_at: now,
      last_error: null,
      updated_at: now,
    }).eq("id", 1);
    await ADMIN.from("agent_status").update({
      nfl_model_status: currentGames?.[0]?.status ?? "unchanged",
      last_nfl_sync_at: now,
      nfl_games_count: currentGames?.[0]?.games_stored ?? 0,
      nfl_model_error: null,
      updated_at: now,
    }).eq("id", 1);
    return new Response(JSON.stringify({
      ok: true,
      unchanged: true,
      source_timestamp: sourceTimestamp,
      status: currentGames?.[0]?.status ?? "unchanged",
      checked_at: now,
    }), { headers: { "Content-Type": "application/json" } });
  }

  const csvResponse = await fetch(SOURCE_URL, {
    headers: {
      "Accept": "text/csv",
      "User-Agent": "AIResearchPredictions/1.0 (attribution: nflverse and schedule maintainer Lee Sharpe)",
    },
    signal: AbortSignal.timeout(30000),
  });
  if (!csvResponse.ok) throw new Error("nflverse games.csv returned HTTP " + csvResponse.status);
  if (!csvResponse.body) throw new Error("nflverse compressed schedule response had no body.");
  const csv = await new Response(
    csvResponse.body.pipeThrough(new DecompressionStream("gzip"))
  ).text();
  if (csv.length < 10000) throw new Error("nflverse decompressed schedule was unexpectedly small.");

  const season = currentNFLSeason();
  const firstSync = !priorSourceTimestamp;
  const games = parseGames(csv, firstSync ? null : season - 2);
  if (games.length < 200) throw new Error("nflverse schedule parser returned too few games; schema may have changed.");

  for (let offset = 0; offset < games.length; offset += 300) {
    const batch = games.slice(offset, offset + 300).map((game) => ({
      ...game,
      source_updated_at: sourceTimestamp,
      observed_at: now,
    }));
    const { error } = await ADMIN.from("agent_nfl_games").upsert(batch, { onConflict: "game_id" });
    if (error) throw error;
  }

  const allGames: Game[] = [];
  for (let offset = 0; offset < 20000; offset += 1000) {
    const { data, error } = await ADMIN.from("agent_nfl_games")
      .select("game_id,season,game_type,week,gameday,away_team,home_team,away_score,home_score,neutral_site,completed")
      .order("gameday", { ascending: true })
      .range(offset, offset + 999);
    if (error) throw error;
    const records = (data ?? []) as Game[];
    allGames.push(...records);
    if (records.length < 1000) break;
  }
  const ordered = allGames.sort((a, b) =>
    String(a.gameday).localeCompare(String(b.gameday)) || a.game_id.localeCompare(b.game_id)
  );
  const features = buildFeatures(ordered);
  const model = buildModel(features.rows, season);
  const generatedAt = new Date().toISOString();
  const predictions: Record<string, unknown>[] = [];
  if (model.validated && model.parameters) {
    const [beta0, betaElo, betaHome] = model.parameters;
    // Each fixture already has a pre-date feature snapshot. Use that exact
    // snapshot instead of final team ratings, which can include later results.
    const pregameById = new Map(features.rows.map((row) => [row.game_id, row]));
    for (const game of ordered) {
      if (game.completed || game.season !== season || game.gameday < new Date().toISOString().slice(0, 10)) continue;
      const pregame = pregameById.get(game.game_id);
      if (!pregame) continue;
      const xElo = pregame.x_elo;
      const xHome = pregame.x_home;
      const pHome = Math.max(0.01, Math.min(0.99, sigmoid(beta0 + betaElo * xElo + betaHome * xHome)));
      predictions.push({
        game_id: game.game_id,
        season: game.season,
        game_type: game.game_type,
        week: game.week,
        gameday: game.gameday,
        home_team: game.home_team,
        away_team: game.away_team,
        neutral_site: game.neutral_site,
        home_win_probability: Number(pHome.toFixed(6)),
        away_win_probability: Number((1 - pHome).toFixed(6)),
        model_version: MODEL_VERSION,
        training_games: model.train_games,
        holdout_games: model.holdout_games,
        holdout_brier: Number((model.holdout_brier ?? 0).toFixed(7)),
        baseline_brier: Number((model.baseline_brier ?? 0).toFixed(7)),
        holdout_accuracy: Number((model.holdout_accuracy ?? 0).toFixed(6)),
        validation_status: "validated",
        generated_at: generatedAt,
      });
    }
  }

  if (model.validated && predictions.length) {
    await ADMIN.from("agent_nfl_predictions").delete().eq("season", season);
    for (let offset = 0; offset < predictions.length; offset += 200) {
      const { error } = await ADMIN.from("agent_nfl_predictions").upsert(
        predictions.slice(offset, offset + 200),
        { onConflict: "game_id" },
      );
      if (error) throw error;
    }
  } else {
    await ADMIN.from("agent_nfl_predictions").delete().eq("season", season);
  }

  const finishedAt = new Date().toISOString();
  const status = model.status;
  const { error: modelStatusError } = await ADMIN.from("agent_nfl_model_status").upsert({
    id: 1,
    status,
    last_sync_at: finishedAt,
    source_updated_at: sourceTimestamp,
    games_stored: ordered.length,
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

  const { error: systemError } = await ADMIN.from("agent_status").update({
    nfl_model_status: status,
    last_nfl_sync_at: finishedAt,
    nfl_games_count: ordered.length,
    nfl_model_error: null,
    updated_at: finishedAt,
  }).eq("id", 1);
  if (systemError) throw systemError;

  return new Response(JSON.stringify({
    ok: true,
    status,
    source_timestamp: sourceTimestamp,
    games_imported: games.length,
    games_stored: ordered.length,
    training_games: model.train_games,
    holdout_games: model.holdout_games,
    holdout_brier: model.holdout_brier,
    baseline_brier: model.baseline_brier,
    holdout_accuracy: model.holdout_accuracy,
    predictions: predictions.length,
    updated_at: finishedAt,
  }), { headers: { "Content-Type": "application/json" } });
}

Deno.serve(async (request: Request) => {
  try {
    return await run(request);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown NFL agent error";
    const timestamp = new Date().toISOString();
    try {
      await ADMIN.from("agent_nfl_model_status").upsert({
        id: 1, status: "error", last_error: message.slice(0, 1200), updated_at: timestamp,
      }, { onConflict: "id" });
      await ADMIN.from("agent_status").update({
        nfl_model_status: "error", nfl_model_error: message.slice(0, 1200), updated_at: timestamp,
      }).eq("id", 1);
    } catch { /* preserve original error */ }
    return new Response(JSON.stringify({ ok: false, error: message }), {
      status: 500, headers: { "Content-Type": "application/json" },
    });
  }
});
