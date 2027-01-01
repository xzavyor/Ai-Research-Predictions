# Source-rights and integration matrix

**Reviewed:** 1 January 2027  
**Purpose:** Internal implementation record for the current public beta. This is an engineering/terms review, not a legal opinion or a guarantee against claims. Confirm the exact license with each provider before launching a paid or large-scale product.

## Status meanings

- **Enabled:** The provider's current published terms appear to permit this precise product use, the integration is configured, and required controls are in place.
- **Link only:** The app links users to the source but does not automatically collect, cache, display or send its content to AI.
- **Disabled pending permission:** An API or feed exists, but the product has not obtained a suitable license/permission or has not resolved third-party rights.
- **Disabled / provider failure:** Terms may allow some use, but the production integration did not pass its actual connectivity test.

## Current enabled source

| Provider | Data | Status | Current use and conditions |
|---|---|---|---|
| [The Odds API](https://the-odds-api.com/) | Multi-bookmaker event odds, event participants, bookmaker names and timestamps | **Enabled once the server API key is configured** | Current published terms support commercial dashboard display, derived values and statistical/ML training, but raw feed resale/redistribution is prohibited. Keep the key server-side. Current free Starter page lists 500 credits/month. One market × one region uses one credit. This app requests one US head-to-head market every two hours, rotating eight sports; each sport is therefore refreshed about every 16 hours, about 360 total credits per 30 days before retries. Display provider/source timestamps and stale status. No bookmaker bet-slip links or wager routing are enabled. |

Official terms: https://the-odds-api.com/terms-and-conditions.html  
Official pricing/coverage: https://the-odds-api.com/  
Official API documentation: https://the-odds-api.com/liveapi/guides/v4/

| [nflverse schedule/results release](https://nflverse.com/data.html) | NFL schedules, team abbreviations, kickoff dates, venue/neutral-site flag and final scores | **Enabled** | The released schedule dataset is published under CC BY 4.0; commercial use and derived models are allowed with attribution. We use only the schedules release and only game identifiers, season/type/week/date, team abbreviations, scores and neutral-site fields. We do not ingest the FTN charting dataset (CC BY-SA 4.0), betting-line columns, logos, team marks, player likenesses, photos or broadcasts. The release timestamp is checked every 30 minutes; the 2.2 MB CSV is downloaded compressed only if its timestamp changes. | Attribute nflverse and schedule maintainer Lee Sharpe; link to https://nflverse.com/data.html. |
| [CollegeFootballData.com](https://collegefootballdata.com/) | FBS games, historical results, pregame Elo fields, team/player statistics and other historical data | **Enabled once the server API key is configured** | Terms effective 12 August 2026 expressly allow commercial websites/apps, private caching, historical analysis, backtesting, feature engineering, model training and commercialization of independently created derived outputs. Raw API data may not be redistributed as a dataset, bulk download, raw feed, public database mirror or substitute API; users must not receive direct/programmatic access to stored raw responses. Free tier currently lists 1,000 shared calls/month; College Football and College Basketball share the same quota pool. The agent uses one season call per two-hour run during a 10-season backfill, then one current-season call every two hours (~360/month). Free tier is historical/basic and does not include the live play-by-play tier. API key is non-transferable and must be server-side. Terms do not grant NCAA/team trademarks, logos, player likenesses, photos, audio or broadcast rights. | Attribution is appreciated and recommended: “Data provided by CollegeFootballData.com.” |

## Link-only publisher and social sources

| Provider | Why not automatically ingested | Product behavior |
|---|---|---|
| [ESPN](https://www.espn.com/) | No commercial feed/API grant for copying, caching, republishing or AI processing has been confirmed for this product. Public pages are not a data license. | Direct links and search only. No scraping, RSS harvesting, video capture, score extraction or AI ingestion. |
| [TikTok](https://www.tiktok.com/) | TikTok's current US terms prohibit automated scraping/crawling/extraction without written authorization; rights in user videos, captions, audio and other creator materials remain separate. | Direct search links only. No scraping, creator-content copying, captions, video downloads or AI processing. |
| [BBC Sport](https://www.bbc.co.uk/terms) | Business use of BBC feeds/metadata requires the applicable permission/license. | Automated RSS/metadata collection disabled. |
| [Google News RSS](https://news.google.com/) | This project has not established a commercial license for automatic collection/caching of query headlines and snippets. | Legacy RSS harvester is disabled and fails closed. |
| Other publishers / podcasts / broadcasts | Copyright, database rights, trademarks, embedded media, platform terms and creator rights differ by source. | Link to the publisher or use a signed feed/API/content license or provider-approved embed. Never assume public visibility grants reuse rights. |

TikTok US terms: https://www.tiktok.com/legal/page/us/terms-of-service/en

## Disabled pending permission or a paid commercial license

| Provider | What was reviewed | Decision |
|---|---|---|
| [Polymarket US](https://polymarket.us/) | Public market/event REST endpoints do not need an API key. However, the Polymarket App Terms effective 23 October 2026 limit market data and analytics to personal, non-commercial use and prohibit redistribution, commercialization of derived works, and AI/ML training absent an express license. | No ingestion, public display, derived analytics or AI processing in this commercial multi-user app until an express license covers the exact use. Personal account eligibility is a separate question. |
| [Polymarket International](https://polymarket.com/tos) | The international platform's terms effective 11 August 2026 prohibit US persons from trading on its platform. | Do not confuse this platform with Polymarket US. No trading links, wallet connections, scraping or market-data ingestion for US users. |
| [SportsDataIO](https://sportsdata.io/) | Its Discovery Lab is for personal, non-commercial use and one-day-delayed data. Public-facing products require a commercial license quoted by league/feed/use case. | Potential future licensed scores, stats, injuries and historical data source. No free Discovery Lab data in this commercial/public app. |
| [TheSportsDB](https://www.thesportsdb.com/) | Free API terms permit development/testing; publishing an app requires Premium/Business. Commercial rights attach to paid tiers, with separate third-party image/logo rights. | No production data collection until the correct paid commercial tier and all image/third-party rights are confirmed. |
| [Sportmonks](https://www.sportmonks.com/terms-of-service/) | Current terms restrict storage, reproduction, transfer and third-party distribution absent written consent; its business-use terms need to be agreed for the exact display/storage model. | No ingestion until the appropriate commercial agreement is obtained. |
| [API-Football](https://www.api-football.com/terms) | Its terms say it does not grant a publication license for data in apps/websites and that underlying league/federation/event rights may require separate authorization. | No ingestion or caching until the provider and underlying rights holders grant the required rights. |
| [SportScore](https://sportscore.com/developers/terms/) | Its terms permit certain attributed early-stage commercial API uses, but the Supabase production egress test returned HTTP 403. The NCAA gridiron page is not a verified API endpoint. | The server-side collector was stopped. Link to its NCAA scoreboard only; don't pretend it is connected. |
| [Kalshi](https://kalshi.com/regulatory) | Public visibility and a public API are not a commercial data license. This product has no written ISV/data-license/AI permission for collection, caching, display to other users or AI analysis. | All market/order-book/candlestick integrations are disabled in code; they fail closed. No Kalshi prices or rules are sent to the AI. |
| Sportsbook operator websites (DraftKings, FanDuel, BetMGM, Caesars, etc.) | Website terms, state availability, account rules and third-party data rights are separate. The Odds API supplies odds from bookmakers under its own agreement; that is not an operator account API or permission to scrape each operator website. | No operator website scraping, account connection, bet-slip deep links, account credentials or automated wagering. |

Additional official references:
- Polymarket terms: https://polymarket.com/tos
- Polymarket US data guide: https://docs.polymarket.us/data-guide/overview
- SportsDataIO data rights: https://sportsdata.io/help/data-rights-and-licensing-questions
- TheSportsDB terms: https://www.thesportsdb.com/docs_terms_of_use.php
- Sportmonks terms: https://www.sportmonks.com/terms-of-service/
- API-Football terms: https://www.api-football.com/terms

## Gambling-age and jurisdiction boundary

This app is a research/analytics product, not an operator. It does not accept deposits, open wagering accounts, route bets, or provide bookmaker bet-slip links.

Arkansas sportsbook terms currently require a user to be at least 21 and physically in Arkansas to place a wager with DraftKings; FanDuel's Arkansas terms similarly exclude users under 21 and require the user to be physically in the state. Availability and age limits differ by operator and state, so the product must not infer eligibility from odds-feed coverage. Do not use this app to facilitate wagering for an ineligible user.

Official Arkansas terms:
- DraftKings: https://sportsbook.draftkings.com/legal/ar-terms-of-use
- FanDuel: https://policies.fanduel.com/SB/AR/2026-08-13T12-06-12.html

## Important distinction: Polymarket US age and data rights

Polymarket US is separate from Polymarket.com. Its official Trust & Safety page describes nationwide US availability except Nevada, and its affiliate guidance says new users must be 18+; it also states sports trading is not currently available in Michigan. Those statements describe venue/account availability, not API data rights for this third-party app.

The Polymarket US public data guide confirms that public market and event REST endpoints do not require an API key. However, the Polymarket App Terms effective 23 October 2026 say supplied market data/analytics is for personal, non-commercial use and prohibit redistribution, commercialization of derived works, and use to train or improve AI/ML without an express license. Therefore this app keeps Polymarket US data disabled pending a written license even though the public endpoint may be callable without credentials. Source rights and personal account eligibility are different questions.

Official references:
- Public data endpoints: https://docs.polymarket.us/data-guide/overview
- Polymarket US eligibility and availability: https://polymarket.us/trust and https://polymarket.us/affiliates
- Polymarket App Terms: https://polymarket.us/tos
- Polymarket.com international terms: https://polymarket.com/tos

## nflverse schedule dataset and NFL model

The public nflverse schedule release is part of the nflverse-data repository. The nflverse data page says most releases (except FTN datasets) are under CC BY 4.0; FTN charting data is CC BY-SA 4.0 and is excluded from this product. The schedules dataset includes NFL game schedules and results dating from 1999 onward, and the source timestamp is updated when the upstream data changes, with updates every few minutes on game days.

The worker checks only the small source timestamp every 30 minutes. If it changes, it downloads the compressed `games.csv.gz` release, parses core schedule/result columns, and stores only those fields. The current integration does not ingest Vegas line columns, player data, FTN data, team logos, photos, audio, broadcast footage or other separately protected media. The model derives its own team Elo ratings from the historical completed scores.

Attribution: “Data provided by nflverse; schedule data maintained by Lee Sharpe.” This is not an NFL-affiliated product. Public release availability is not a warranty or uptime SLA.

Official references:
- Data catalog, schedule fields, license split and update cadence: https://nflverse.com/data.html
- Schedule data release: https://github.com/nflverse/nflverse-data/releases/tag/schedules
- Maintainer source: https://github.com/nflverse/nfldata

## CollegeFootballData.com terms and the model backfill

The provider's current Terms of Use are effective 12 August 2026. They explicitly allow commercial apps, dashboards, private caching, historical analysis, backtesting, feature engineering, model training and commercialization of independently created derived predictions. They prohibit exposing stored raw responses to third parties, bulk redistributing the data, or operating a raw-feed/database-mirror substitute API. The terms state that the provider does not grant team/conference/NCAA trademarks, logos, player likenesses, photos, audio or broadcast rights. The API key is non-transferable and must remain server-side.

The current Free tier is 1,000 API calls per month and is a historical/basic tier; the provider's tier documentation identifies live play-by-play as paid-tier data. The agent therefore uses historical FBS game results and Elo fields; it does not claim to supply live in-game play-by-play. A season-wide games request is used to keep API call volume small. College Football and College Basketball share a quota pool.

Official references:
- Terms: https://collegefootballdata.com/terms
- Current tiers: https://collegefootballdata.com/api-tiers
- API docs: https://api.collegefootballdata.com/api/docs
- Data availability and update frequency: https://collegefootballdata.com/about

## Engineering controls in this repository

- Publisher/site scraping and Google News RSS collection are not used by the current app.
- Kalshi live data functions fail closed until written authorization is obtained and a reviewed implementation is approved.
- Provider credentials are server-side Edge Function secrets, never in browser code, GitHub files or chat.
- The Odds API raw quote-snapshot table has no public/anonymous/authenticated grants. The public dashboard reads event metadata and derived consensus only.
- The AI note organizer receives user-authored notes and URL references only. It does not fetch URLs or ingest ESPN/TikTok/BBC/Google News content, bookmaker raw feeds or Kalshi data.
- No automatic bets, account linking, payment processing or affiliate bet-slip links.
- All feed errors, credit quotas, timestamps and stale states must be surfaced rather than replaced with invented numbers.

## Release gate before public commercialization

1. Obtain written provider confirmation for the exact commercial app and each data feed.
2. Confirm upstream league, federation, image, trademark, music, video and creator-content rights where applicable.
3. Have counsel review gambling-adjacent marketing, geofencing, age handling, promotions/affiliate rules and state-by-state availability.
4. Complete privacy, security, backup/restore, logging, incident response and uptime reviews.
5. Publish attribution, data freshness, methodology, terms and disclaimers; keep no-wager functionality until separately reviewed and approved.
