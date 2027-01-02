import { createClient } from "npm:@supabase/supabase-js@2";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL") ?? "";
const SERVICE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? Deno.env.get("SUPABASE_SECRET_KEY") ?? "";
const ODDS_API_KEY = Deno.env.get("THE_ODDS_API_KEY") ?? "";
const ODDS_API_BASE = "https://api.the-odds-api.com/v4/sports/";
const CATALOG_URL = "https://api.the-odds-api.com/v4/sports/";
const SPORT_ROTATION = [
  "college_football",
  "nfl",
  "nba",
  "college_basketball",
  "mlb",
  "nhl",
  "soccer",
  "tennis",
] as const;

type SportCatalogItem = {
  key?: string;
  group?: string;
  title?: string;
  active?: boolean;
  has_outrights?: boolean;
};

async function fetchSportCatalog(): Promise<SportCatalogItem[]> {
  const response = await fetch(CATALOG_URL, {
    headers: {
      "x-api-key": ODDS_API_KEY,
      "Accept": "application/json",
      "User-Agent": "AIResearchPredictions/1.0",
    },
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) {
    if (response.status === 401) throw new Error("The Odds API rejected THE_ODDS_API_KEY during the free sport-catalog check.");
    throw new Error("The Odds API sport catalog returned HTTP " + response.status);
  }
  const payload = await response.json();
  if (!Array.isArray(payload)) throw new Error("The Odds API sport catalog returned an unexpected response.");
  return payload.filter((item) => item && typeof item === "object") as SportCatalogItem[];
}

function pickSportKey(category: typeof SPORT_ROTATION[number], catalog: SportCatalogItem[], rotationCycle: number): string | null {
  const active = catalog.filter((item) => item.active === true && item.has_outrights !== true && typeof item.key === "string");
  const exact: Record<string, string> = {
    college_football: "americanfootball_ncaaf",
    nfl: "americanfootball_nfl",
    nba: "basketball_nba",
    college_basketball: "basketball_ncaab",
    mlb: "baseball_mlb",
    nhl: "icehockey_nhl",
  };
  if (exact[category]) {
    const match = active.find((item) => item.key === exact[category]);
    return match?.key ?? null;
  }
  const prefix = category === "soccer" ? "soccer_" : "tennis_";
  const competitions = active
    .filter((item) => item.key?.startsWith(prefix))
    .map((item) => item.key as string)
    .sort();
  if (!competitions.length) return null;
  if (category === "soccer") {
    const preferred = competitions.find((key) => key === "soccer_epl");
    if (preferred) return preferred;
  }
  return competitions[rotationCycle % competitions.length];
}
const PROVIDER_URL = "https://the-odds-api.com/";

const admin = createClient(SUPABASE_URL, SERVICE_KEY, {
  auth: { persistSession: false, autoRefreshToken: false },
});

function text(value: unknown, max = 180): string {
  return typeof value === "string" ? value.trim().slice(0, max) : "";
}
function implied(price: unknown): number | null {
  const value = Number(price);
  if (!Number.isFinite(value) || value === 0 || Math.abs(value) > 100000) return null;
  return value > 0 ? 100 / (value + 100) : Math.abs(value) / (Math.abs(value) + 100);
}
function decimal(price: unknown): number | null {
  const value = Number(price);
  if (!Number.isFinite(value) || value === 0 || Math.abs(value) > 100000) return null;
  return value > 0 ? 1 + value / 100 : 1 + 100 / Math.abs(value);
}
async function hash(value: string): Promise<string> {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return Array.from(new Uint8Array(bytes)).map((n) => n.toString(16).padStart(2, "0")).join("");
}
function validDate(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const date = new Date(value);
  return Number.isFinite(date.getTime()) ? date.toISOString() : null;
}
async function parseEvent(event: Record<string, unknown>, observedAt: string) {
  const eventId = text(event.id, 120);
  const home = text(event.home_team);
  const away = text(event.away_team);
  if (!eventId || !home || !away) return null;

  const eventRow = {
    event_id: eventId,
    sport_key: text(event.sport_key, 100),
    sport_title: text(event.sport_title, 100) || text(event.sport_key, 100),
    home_team: home,
    away_team: away,
    commence_time: validDate(event.commence_time),
    source: "The Odds API",
    source_url: PROVIDER_URL,
    last_observed_at: observedAt,
    updated_at: observedAt,
  };

  const bookmakers = Array.isArray(event.bookmakers) ? event.bookmakers : [];
  const bookProbabilities: Array<Record<string, number>> = [];
  const quoteRows: Array<Record<string, unknown>> = [];
  const bestLines = new Map<string, { price: number; book: string }>();
  const booksSeen = new Set<string>();

  for (const rawBook of bookmakers) {
    if (!rawBook || typeof rawBook !== "object") continue;
    const book = rawBook as Record<string, unknown>;
    const bookKey = text(book.key, 80);
    const bookTitle = text(book.title, 120) || bookKey || "Unknown bookmaker";
    if (!bookKey) continue;
    const markets = Array.isArray(book.markets) ? book.markets : [];
    for (const rawMarket of markets) {
      if (!rawMarket || typeof rawMarket !== "object") continue;
      const market = rawMarket as Record<string, unknown>;
      if (market.key !== "h2h") continue;
      const outcomes = Array.isArray(market.outcomes) ? market.outcomes : [];
      const rawProbabilities = new Map<string, number>();
      const cleanOutcomes: Array<{ name: string; price: number; raw: number }> = [];
      for (const rawOutcome of outcomes) {
        if (!rawOutcome || typeof rawOutcome !== "object") continue;
        const outcome = rawOutcome as Record<string, unknown>;
        const name = text(outcome.name);
        const p = implied(outcome.price);
        const price = Number(outcome.price);
        if (!name || p === null || !Number.isInteger(price)) continue;
        rawProbabilities.set(name, p);
        cleanOutcomes.push({ name, price, raw: p });
      }
      const overround = Array.from(rawProbabilities.values()).reduce((a, b) => a + b, 0);
      if (cleanOutcomes.length < 2 || overround <= 0) continue;
      const devigged: Record<string, number> = {};
      for (const outcome of cleanOutcomes) {
        devigged[outcome.name] = outcome.raw / overround;
        const previous = bestLines.get(outcome.name);
        if (!previous || outcome.price > previous.price) {
          bestLines.set(outcome.name, { price: outcome.price, book: bookTitle });
        }
      }
      bookProbabilities.push(devigged);
      booksSeen.add(bookKey);

      const update = validDate(market.last_update) ?? validDate(book.last_update);
      for (const outcome of cleanOutcomes) {
        const noVig = devigged[outcome.name];
        const decimalPrice = decimal(outcome.price);
        const snapshotHash = await hash([
          eventId, bookKey, "h2h", outcome.name, observedAt,
        ].join("|"));
        quoteRows.push({
          snapshot_hash: snapshotHash,
          event_id: eventId,
          bookmaker_key: bookKey,
          bookmaker_title: bookTitle,
          market_key: "h2h",
          outcome_name: outcome.name,
          price_american: outcome.price,
          decimal_price: decimalPrice,
          raw_implied_probability: Number(outcome.raw.toFixed(6)),
          no_vig_probability: Number(noVig.toFixed(6)),
          bookmaker_updated_at: update,
          observed_at: observedAt,
        });
      }
    }
  }

  const means: Record<string, number[]> = {};
  for (const book of bookProbabilities) {
    for (const [outcome, probability] of Object.entries(book)) {
      (means[outcome] ??= []).push(probability);
    }
  }
  const averages: Record<string, number> = {};
  for (const [outcome, values] of Object.entries(means)) {
    if (values.length) averages[outcome] = values.reduce((a, b) => a + b, 0) / values.length;
  }
  const sum = Object.values(averages).reduce((a, b) => a + b, 0);
  const consensusRows = sum > 0 ? Object.entries(averages).map(([outcome, probability]) => {
    const best = bestLines.get(outcome);
    return {
      event_id: eventId,
      outcome_name: outcome,
      consensus_probability: Number((probability / sum).toFixed(6)),
      books_count: means[outcome]?.length ?? 0,
      best_price_american: best?.price ?? null,
      best_bookmaker: best?.book ?? null,
      observed_at: observedAt,
    };
  }) : [];

  return {
    eventRow,
    quoteRows,
    consensusRows,
    booksSeen: booksSeen.size,
  };
}

async function updateStatus(patch: Record<string, unknown>) {
  await admin.from("agent_status").upsert({
    id: 1,
    updated_at: new Date().toISOString(),
    kalshi_status: "disabled_pending_written_authorization_and_arkansas_legal_review",
    tiktok_status: "disabled_no_automated_scraping",
    publisher_news_status: "link_only_pending_specific_publisher_rights",
    ...patch,
  }, { onConflict: "id" });
}

async function run(request: Request) {
  if (request.method !== "POST") {
    return new Response(JSON.stringify({ ok: false, error: "POST required" }), {
      status: 405, headers: { "Content-Type": "application/json" },
    });
  }
  if (!SUPABASE_URL || !SERVICE_KEY) {
    return new Response(JSON.stringify({ ok: false, error: "Agent storage is not configured" }), {
      status: 500, headers: { "Content-Type": "application/json" },
    });
  }
  const token = request.headers.get("x-agent-token") ?? "";
  const { data: authorized, error: authError } = await admin.rpc("verify_sports_agent_token", { p_token: token });
  if (authError || authorized !== true) {
    return new Response(JSON.stringify({ ok: false, error: "Unauthorized" }), {
      status: 401, headers: { "Content-Type": "application/json" },
    });
  }

  if (!ODDS_API_KEY) {
    await updateStatus({
      status: "needs_provider_key",
      last_heartbeat: new Date().toISOString(),
      odds_status: "needs_the_odds_api_key",
      odds_error: "Add THE_ODDS_API_KEY in Supabase Edge Function Secrets. No odds data request was made.",
    });
    return new Response(JSON.stringify({
      ok: true,
      configured: false,
      status: "needs_provider_key",
      message: "The scheduled worker is installed but requires a The Odds API key.",
    }), { headers: { "Content-Type": "application/json" } });
  }

  const { data: claimed, error: claimError } = await admin.rpc("claim_sports_agent_run", {
    p_min_interval_seconds: 6600,
  });
  if (claimError) throw claimError;
  if (claimed !== true) {
    return new Response(JSON.stringify({ ok: true, skipped: "refresh interval not due" }), {
      headers: { "Content-Type": "application/json" },
    });
  }

  const rotationSlot = Math.floor(Date.now() / (2 * 60 * 60 * 1000));
  const selectedCategory = SPORT_ROTATION[rotationSlot % SPORT_ROTATION.length];
  const rotationCycle = Math.floor(rotationSlot / SPORT_ROTATION.length);
  const startedAt = new Date().toISOString();
  const { data: runRow, error: insertError } = await admin.from("agent_run_log")
    .insert({ status: "running", started_at: startedAt }).select("id").single();
  if (insertError) throw insertError;

  const catalog = await fetchSportCatalog();
  const selectedSportKey = pickSportKey(selectedCategory, catalog, rotationCycle);
  if (!selectedSportKey) {
    const finishedAt = new Date().toISOString();
    const message = "No active odds catalog key is currently available for " + selectedCategory + ". No billable odds request was made.";
    await admin.from("agent_run_log").update({
      completed_at: finishedAt,
      status: "no_active_sport_key",
      odds_error: message,
    }).eq("id", runRow.id);
    await updateStatus({
      status: "no_active_sport_key",
      last_heartbeat: finishedAt,
      odds_status: "no_active_sport_key",
      odds_error: message,
      odds_last_sport_key: null,
    });
    return new Response(JSON.stringify({
      ok: true,
      status: "no_active_sport_key",
      category: selectedCategory,
      catalog_entries: catalog.length,
      billable_odds_requests: 0,
      message,
    }), { headers: { "Content-Type": "application/json" } });
  }

  let apiResponse: Response;
  try {
    apiResponse = await fetch(
      ODDS_API_BASE + selectedSportKey + "/odds?regions=us&markets=h2h&oddsFormat=american&dateFormat=iso",
      {
        headers: {
          "x-api-key": ODDS_API_KEY,
          "Accept": "application/json",
          "User-Agent": "AIResearchPredictions/1.0",
        },
        signal: AbortSignal.timeout(20000),
      },
    );
  } catch (error) {
    const message = error instanceof Error ? error.message : "Provider request failed";
    await admin.from("agent_run_log").update({
      completed_at: new Date().toISOString(),
      status: "error",
      odds_error: message.slice(0, 1000),
    }).eq("id", runRow.id);
    await updateStatus({
      status: "error",
      odds_status: "provider_unreachable",
      last_heartbeat: new Date().toISOString(),
      odds_error: message.slice(0, 1000),
    });
    throw error;
  }

  const remainingHeader = apiResponse.headers.get("x-requests-remaining");
  const usedHeader = apiResponse.headers.get("x-requests-used");
  const remaining = remainingHeader !== null && /^\d+$/.test(remainingHeader) ? Number(remainingHeader) : null;
  if (apiResponse.status === 401) throw new Error("The Odds API rejected THE_ODDS_API_KEY.");
  if (apiResponse.status === 429) throw new Error("The Odds API quota or rate limit was reached.");
  if (!apiResponse.ok) throw new Error("The Odds API returned HTTP " + apiResponse.status);

  const payload = await apiResponse.json();
  if (!Array.isArray(payload)) throw new Error("The Odds API returned an unexpected response body.");
  const observedAt = new Date().toISOString();
  const parsed = [];
  for (const event of payload) {
    if (!event || typeof event !== "object") continue;
    const item = await parseEvent(event as Record<string, unknown>, observedAt);
    if (item) parsed.push(item);
  }

  let quoteCount = 0;
  let consensusCount = 0;
  const totalBooks = new Set<string>();
  for (let i = 0; i < parsed.length; i += 1) {
    const item = parsed[i];
    const { error: eventError } = await admin.from("agent_odds_events")
      .upsert(item.eventRow, { onConflict: "event_id" });
    if (eventError) throw eventError;
    for (const quote of item.quoteRows) {
      totalBooks.add(String(quote.bookmaker_key));
    }
    for (let i = 0; i < item.quoteRows.length; i += 100) {
      const { error } = await admin.from("agent_odds_quotes")
        .upsert(item.quoteRows.slice(i, i + 100), { onConflict: "snapshot_hash" });
      if (error) throw error;
    }
    if (item.consensusRows.length) {
      const { error } = await admin.from("agent_odds_consensus_history").insert(item.consensusRows);
      if (error) throw error;
    }
    quoteCount += item.quoteRows.length;
    consensusCount += item.consensusRows.length;
  }

  const cutoff = new Date(Date.now() - 90 * 24 * 60 * 60 * 1000).toISOString();
  await admin.from("agent_odds_quotes").delete().lt("observed_at", cutoff);
  await admin.from("agent_odds_consensus_history").delete().lt("observed_at", cutoff);

  const finishedAt = new Date().toISOString();
  const runStatus = payload.length > 0 ? "healthy" : "no_current_events";
  const { error: runUpdateError } = await admin.from("agent_run_log").update({
    completed_at: finishedAt,
    status: runStatus,
    odds_events_seen: parsed.length,
    odds_books_seen: totalBooks.size,
    odds_requests_remaining: remaining,
    odds_error: null,
  }).eq("id", runRow.id);
  if (runUpdateError) throw runUpdateError;

  const { error: statusError } = await admin.from("agent_status").upsert({
    id: 1,
    status: runStatus,
    last_heartbeat: finishedAt,
    last_odds_refresh_at: finishedAt,
    odds_event_count: parsed.length,
    odds_books_count: totalBooks.size,
    odds_requests_remaining: remaining,
    odds_status: "connected",
    odds_last_sport_key: selectedSportKey,
    odds_error: null,
    live_scores_status: "odds_events_available_scores_provider_not_connected",
    last_error: null,
    updated_at: finishedAt,
  }, { onConflict: "id" });
  if (statusError) throw statusError;

  return new Response(JSON.stringify({
    ok: true,
    status: runStatus,
    category: selectedCategory,
    sport_key: selectedSportKey,
    events: parsed.length,
    quotes: quoteCount,
    consensus_rows: consensusCount,
    bookmakers: totalBooks.size,
    credits_remaining: remaining,
    credits_used: usedHeader,
    updated_at: finishedAt,
  }), { headers: { "Content-Type": "application/json" } });
}

Deno.serve(async (request: Request) => {
  try {
    return await run(request);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown odds-agent error";
    try {
      await updateStatus({
        status: "error",
        last_heartbeat: new Date().toISOString(),
        odds_status: "error",
        odds_error: message.slice(0, 1000),
        last_error: message.slice(0, 1000),
      });
    } catch { /* preserve original error */ }
    return new Response(JSON.stringify({ ok: false, error: message }), {
      status: 500, headers: { "Content-Type": "application/json" },
    });
  }
});
