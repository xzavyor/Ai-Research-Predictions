import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { createClient } from "@supabase/supabase-js";
import "./styles.css";

const SUPABASE_URL = import.meta.env.VITE_SUPABASE_URL || "";
const SUPABASE_KEY = import.meta.env.VITE_SUPABASE_ANON_KEY || "";
const supabase = SUPABASE_URL && SUPABASE_KEY ? createClient(SUPABASE_URL, SUPABASE_KEY) : null;

const SPORTS = [
  ["All sports", ""], ["NFL", "americanfootball_nfl"], ["College Football", "americanfootball_ncaaf"],
  ["NBA", "basketball_nba"], ["College Basketball", "basketball_ncaab"], ["MLB", "baseball_mlb"],
  ["NHL", "icehockey_nhl"], ["Soccer", "soccer_"], ["Tennis", "tennis"]
];
const SOURCES = [
  ["The Odds API", "https://the-odds-api.com/", "Licensed bookmaker odds and market snapshots."],
  ["CollegeFootballData", "https://collegefootballdata.com/", "Historical college football data and pregame Elo features."],
  ["nflverse", "https://nflverse.com/", "NFL schedules and historical results."],
  ["ESPN", "https://www.espn.com/", "Publisher coverage; links only."],
  ["BBC Sport", "https://www.bbc.com/sport", "Publisher coverage; links only."]
];
const fmtTime = (value) => value ? new Date(value).toLocaleString([], {month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}) : "Time unavailable";
const pct = (value) => Number.isFinite(Number(value)) ? (Number(value) * 100).toFixed(1) + "%" : "—";

function App() {
  const [page,setPage] = useState("Sports Board");
  const [sport,setSport] = useState("");
  const [events,setEvents] = useState([]);
  const [consensus,setConsensus] = useState([]);
  const [status,setStatus] = useState(null);
  const [loading,setLoading] = useState(true);
  const [dataError,setDataError] = useState("");
  const [session,setSession] = useState(null);
  const [authMode,setAuthMode] = useState("signin");
  const [email,setEmail] = useState("");
  const [password,setPassword] = useState("");
  const [authBusy,setAuthBusy] = useState(false);
  const [authMessage,setAuthMessage] = useState("");
  const [watchlist,setWatchlist] = useState([]);
  const [watchText,setWatchText] = useState("");
  const [reports,setReports] = useState([]);
  const [trades,setTrades] = useState([]);
  const [refreshing,setRefreshing] = useState(false);

  async function loadPublic() {
    if (!supabase) { setDataError("Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to the Render environment to connect public market data."); setLoading(false); return; }
    setRefreshing(true);
    const cutoff = new Date(Date.now()-4*60*60*1000).toISOString();
    const fresh = new Date(Date.now()-18*60*60*1000).toISOString();
    const [ev,co,st] = await Promise.all([
      supabase.from("agent_odds_events").select("event_id,sport_key,sport_title,home_team,away_team,commence_time,last_observed_at,source_url").gte("commence_time",cutoff).gte("last_observed_at",fresh).order("commence_time").limit(60),
      supabase.from("agent_odds_consensus_history").select("event_id,outcome_name,consensus_probability,books_count,best_price_american,best_bookmaker,observed_at").order("observed_at",{ascending:false}).limit(500),
      supabase.from("agent_status").select("status,last_heartbeat,last_odds_refresh_at,odds_event_count,odds_books_count,odds_requests_remaining,odds_status,odds_error,cfbd_status,nfl_model_status").eq("id",1).maybeSingle()
    ]);
    if (ev.error) setDataError("Public market data could not be loaded. Check that the Supabase public read policies are enabled.");
    else { setEvents(ev.data || []); setDataError(""); }
    setConsensus(co.data || []);
    setStatus(st.data || null);
    setLoading(false);
    setRefreshing(false);
  }

  async function loadPrivate(user) {
    if (!supabase || !user) return;
    const [w,r,t] = await Promise.all([
      supabase.from("research_watchlist").select("id,question,created_at").order("created_at",{ascending:false}),
      supabase.from("research_reports").select("id,question,brief,evidence_level,created_at").order("created_at",{ascending:false}).limit(50),
      supabase.from("paper_trades").select("id,ticker,side,entry_price,contracts,status,result,created_at").order("id",{ascending:false}).limit(100)
    ]);
    setWatchlist(w.data || []); setReports(r.data || []); setTrades(t.data || []);
  }

  useEffect(() => {
    loadPublic();
    const timer = setInterval(loadPublic,60000);
    if (supabase) {
      supabase.auth.getSession().then(({data}) => { setSession(data.session); if(data.session) loadPrivate(data.session.user); });
      const {data:{subscription}} = supabase.auth.onAuthStateChange((_event,next) => {
        setSession(next);
        if(next) loadPrivate(next.user); else {setWatchlist([]);setReports([]);setTrades([]);}
      });
      return () => {clearInterval(timer);subscription.unsubscribe();};
    }
    return () => clearInterval(timer);
  }, []);

  const latest = useMemo(() => {
    const map = new Map();
    for (const row of consensus) {
      const key = row.event_id + "|" + row.outcome_name;
      if (!map.has(key)) map.set(key,row);
    }
    return map;
  },[consensus]);
  const visibleEvents = useMemo(() => events.filter(e => !sport || (sport.endsWith("_") ? (e.sport_key||"").startsWith(sport) : sport==="tennis" ? (e.sport_key||"").includes("tennis") : e.sport_key===sport)),[events,sport]);
  const allRows = useMemo(() => visibleEvents.map(event => ({...event,outcomes:[...latest.values()].filter(row=>row.event_id===event.event_id).sort((a,b)=>Number(b.consensus_probability)-Number(a.consensus_probability))})),[visibleEvents,latest]);

  async function submitAuth(e) {
    e.preventDefault(); setAuthBusy(true); setAuthMessage("");
    try {
      if (!supabase) throw new Error("Website authentication is not configured yet.");
      const result = authMode==="signup"
        ? await supabase.auth.signUp({email:email.trim(),password,options:{emailRedirectTo:window.location.origin}})
        : await supabase.auth.signInWithPassword({email:email.trim(),password});
      if (result.error) throw result.error;
      if (authMode==="signup" && !result.data.session) setAuthMessage("Account created. Check your inbox to confirm your email, then sign in.");
      else {setAuthMessage("Signed in successfully.");setPage("Sports Board");}
    } catch(err) {setAuthMessage(err.message || "Authentication failed.");}
    finally {setAuthBusy(false);}
  }

  async function addWatch(e) {
    e.preventDefault();
    const q=watchText.trim();
    if(!q || q.length<5 || !session) return;
    const {error}=await supabase.from("research_watchlist").insert({user_id:session.user.id,question:q});
    if(error) setAuthMessage(error.message); else {setWatchText("");loadPrivate(session.user);}
  }
  async function removeWatch(id) {
    await supabase.from("research_watchlist").delete().eq("id",id);
    setWatchlist(rows=>rows.filter(r=>r.id!==id));
  }

  const nav = ["Sports Board","Overview","Discover","Sources","Research Lab","My Watchlist","Practice Portfolio","Research History","Account"];
  const privatePage = ["My Watchlist","Practice Portfolio","Research History"].includes(page);
  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><span className="brand-mark">✦</span><span><b>AI RESEARCH</b><small>PREDICTIONS</small></span></div>
      <div className="nav-label">WORKSPACE</div>
      {nav.map(item => <button key={item} className={"nav-item "+(page===item?"active":"")} onClick={()=>setPage(item)}>{item==="Sports Board"?"◈":item==="Overview"?"▦":item==="Discover"?"⌕":item==="Sources"?"◎":item==="Research Lab"?"✧":item==="My Watchlist"?"☆":item==="Practice Portfolio"?"▤":item==="Research History"?"◷":"◉"}<span>{item}</span>{privatePage&&item===page&&!session?<em>LOCKED</em>:null}</button>)}
      <div className="sidebar-foot"><span className="status-dot"/> PUBLIC BETA <p>Markets and public research stay open without an account.</p>{session?<><small>{session.user.email}</small><button className="signout" onClick={()=>supabase.auth.signOut()}>Sign out</button></>:<button className="side-login" onClick={()=>setPage("Account")}>Sign in / Create account</button>}</div>
    </aside>
    <main className="main">
      <header className="topbar"><div><span className="eyebrow">INDEPENDENT MARKET INTELLIGENCE</span><h1>{page}</h1></div><div className="top-actions"><span className="live-pill"><i/> PUBLIC DATA</span><button className="refresh" onClick={loadPublic} disabled={refreshing}>{refreshing?"Refreshing…":"↻ Refresh"}</button></div></header>
      {page==="Sports Board" && <><section className="hero"><div className="hero-copy"><span className="eyebrow mint">SPORTS INTELLIGENCE · PUBLIC ACCESS</span><h2>Know the market.<br/><span>Question the consensus.</span></h2><p>Compare bookmaker pricing, no-vig market consensus, event timing and your own research in one clear workspace.</p><div className="hero-note">No account required to explore public markets</div></div><div className="hero-orbit"><div className="orbit-ring ring-one"/><div className="orbit-ring ring-two"/><div className="orbit-core">✦</div><div className="orbit-tag tag-top">MARKET DATA</div><div className="orbit-tag tag-bottom">RESEARCH FIRST</div></div></section>
        <section className="metrics"><Metric label="Upcoming events" value={visibleEvents.length}/><Metric label="Books in latest pull" value={status?.odds_books_count ?? "—"}/><Metric label="Feed status" value={status?.odds_status?.replaceAll("_"," ") || "Waiting"}/><Metric label="Last refresh" value={fmtTime(status?.last_odds_refresh_at)}/></section>
        <div className="section-head"><div><span className="eyebrow">MARKET DIRECTORY</span><h2>Explore sports</h2></div><span className="muted">Snapshots refresh automatically · about every 60 seconds</span></div>
        <div className="sport-tabs">{SPORTS.map(([label,key])=><button key={label} className={sport===key?"selected":""} onClick={()=>setSport(key)}>{label}</button>)}</div>
        <section className="analytics-grid"><div className="analytics-card"><div className="analytics-head"><div><span className="eyebrow">LIVE MARKET DISTRIBUTION</span><h3>Consensus probability</h3></div><span className="chart-unit">PERCENT</span></div><div className="prob-chart">{allRows.flatMap(e=>e.outcomes.slice(0,2).map(o=>({event:e.away_team+" vs "+e.home_team,label:o.outcome_name,p:Number(o.consensus_probability)*100}))).slice(0,8).map(r=><div className="prob-row" key={r.event+r.label}><div className="prob-meta"><span>{r.event} · {r.label}</span><b>{Number.isFinite(r.p)?r.p.toFixed(1)+"%":"—"}</b></div><div className="prob-track"><i style={{width:Math.max(0,Math.min(100,r.p))+"%"}}/></div></div>)}{!allRows.some(e=>e.outcomes.length)&&<p className="muted">Probability charts appear when market snapshots are available.</p>}</div></div><div className="analytics-card"><div className="analytics-head"><div><span className="eyebrow">TEAM PERFORMANCE</span><h3>Yards & matchup metrics</h3></div><span className="chart-unit">DATA STATUS</span></div><div className="yard-empty"><div className="yard-icon">↗</div><b>Team yardage comparison is being connected</b><p>Passing yards, rushing yards, total offense, yards allowed and opponent averages will appear here when verified game-stat feeds are connected. We won't fill this with made-up numbers.</p><span className="data-tag">WAITING FOR VERIFIED TEAM STATS</span></div></div></section>{dataError&&<div className="notice">{dataError}</div>}
        {loading?<div className="empty">Loading public market data…</div>:allRows.length===0?<div className="empty"><b>No fresh events in this feed yet.</b><p>Feeds rotate on a schedule. An empty board does not mean no games are scheduled.</p></div>:<div className="event-list">{allRows.map(event=><article className="event-card" key={event.event_id}><div className="event-top"><div><span className="eyebrow">{event.sport_title||"SPORTS"} · {fmtTime(event.commence_time)}</span><h3>{event.away_team} <span>vs</span> {event.home_team}</h3></div><span className="snapshot">MARKET SNAPSHOT</span></div>{event.outcomes.length?<div className="outcome-grid">{event.outcomes.slice(0,3).map(o=><div className="outcome" key={o.outcome_name}><span>{o.outcome_name}</span><b>{pct(o.consensus_probability)}</b><div className="bar"><i style={{width:pct(o.consensus_probability)}}/></div><small>{o.books_count||0} books · Best {o.best_price_american==null?"—":Number(o.best_price_american)>0?"+"+o.best_price_american:o.best_price_american} {o.best_bookmaker||""}</small></div>)}</div>:<p className="muted">Event found, but no valid two-sided quotes are available in this snapshot.</p>}<div className="event-foot">Market consensus, not an independently validated forecast or a bet instruction. Last observed {fmtTime(event.last_observed_at)}.</div></article>)}</div>}
      </>}
      {page==="Overview"&&<><section className="page-intro"><span className="eyebrow mint">PUBLIC RESEARCH STATUS</span><h2>Evidence before confidence.</h2><p>Market snapshots, model quality gates and source coverage in one place.</p></section><section className="metrics"><Metric label="Odds feed" value={status?.odds_status?.replaceAll("_"," ")||"Not configured"}/><Metric label="College football model" value={status?.cfbd_status?.replaceAll("_"," ")||"—"}/><Metric label="NFL model" value={status?.nfl_model_status?.replaceAll("_"," ")||"—"}/><Metric label="Latest heartbeat" value={fmtTime(status?.last_heartbeat)}/></section><div className="panel"><h3>How to read the board</h3><p>Bookmaker percentages are a no-vig market consensus, not the app’s independent prediction. Model forecasts only appear after time-ordered holdout checks beat a historical baseline. A historical pass does not guarantee future accuracy or profitable outcomes.</p></div></>}
      {page==="Discover"&&<><section className="page-intro"><span className="eyebrow mint">SOURCE DISCOVERY</span><h2>Go to the original source.</h2><p>Publisher pages and league resources are linked directly. We do not scrape or republish restricted publisher content.</p></section><div className="source-grid">{SOURCES.map(s=><a className="source-card" href={s[1]} target="_blank" rel="noreferrer" key={s[0]}><span className="eyebrow">EXTERNAL SOURCE ↗</span><h3>{s[0]}</h3><p>{s[2]}</p></a>)}</div></>}
      {page==="Sources"&&<><section className="page-intro"><span className="eyebrow mint">DATA GOVERNANCE</span><h2>Sources & permissions.</h2><p>Data access is governed by provider terms, not simply by whether an endpoint is public.</p></section><div className="source-grid">{SOURCES.slice(0,3).map(s=><div className="source-card" key={s[0]}><span className="eyebrow">DOCUMENTED SOURCE</span><h3>{s[0]}</h3><p>{s[2]}</p><a href={s[1]} target="_blank" rel="noreferrer">Provider website ↗</a></div>)}</div><div className="panel"><h3>Restricted integrations</h3><p>Kalshi and Polymarket ingestion remain disabled pending written product-specific permissions. No real-money orders are accepted, routed or executed.</p></div></>}
      {page==="Research Lab"&&<><section className="page-intro"><span className="eyebrow mint">RESEARCH WORKSPACE</span><h2>Build a case, not a hunch.</h2><p>Use your own notes and source links. Save private research history when signed in.</p></section>{session?<div className="panel"><p>Private research saving is available in your account. Start by adding a topic to your watchlist.</p><button className="primary" onClick={()=>setPage("My Watchlist")}>Open watchlist</button></div>:<SignInPrompt onClick={()=>setPage("Account")}/>}</>}
      {page==="My Watchlist"&&<><PrivateHeader signed={!!session} onLogin={()=>setPage("Account")} title="Your saved research topics" desc="Keep questions you want to revisit in one private place."/>{session&&<><form className="inline-form" onSubmit={addWatch}><input value={watchText} onChange={e=>setWatchText(e.target.value)} placeholder="Add a research question…" minLength="5" maxLength="300"/><button className="primary">Save topic</button></form><div className="saved-list">{watchlist.map(w=><div className="saved-row" key={w.id}><span>{w.question}</span><button onClick={()=>removeWatch(w.id)}>Remove</button></div>)}</div></>}</>}
      {page==="Practice Portfolio"&&<><PrivateHeader signed={!!session} onLogin={()=>setPage("Account")} title="Simulated positions" desc="Practice only. No real-money orders, deposits or execution."/>{session&&<div className="panel"><div className="metrics compact"><Metric label="Open positions" value={trades.filter(t=>t.status==="OPEN").length}/><Metric label="Settled positions" value={trades.filter(t=>t.status==="SETTLED").length}/><Metric label="Practice only" value="100%"/></div>{trades.length?trades.map(t=><div className="saved-row" key={t.id}><span><b>{t.ticker}</b> · {t.side} · {t.contracts} contracts · {t.entry_price}¢</span><span className="muted">{t.status}</span></div>):<p className="muted">No practice positions yet.</p>}</div>}</>}
      {page==="Research History"&&<><PrivateHeader signed={!!session} onLogin={()=>setPage("Account")} title="Saved research" desc="Your private briefs and source references."/>{session&&<div className="saved-list">{reports.map(r=><article className="panel" key={r.id}><span className="eyebrow">{r.evidence_level} · {fmtTime(r.created_at)}</span><h3>{r.question}</h3><p>{r.brief}</p></article>)}{!reports.length&&<p className="muted">No saved research yet.</p>}</div>}</>}
      {page==="Account"&&<section className="auth-wrap"><div className="auth-copy"><span className="eyebrow mint">YOUR PRIVATE WORKSPACE</span><h2>Sign in when<br/>you need your own tools.</h2><p>Sports markets, public forecasts and public research stay open to everyone. An account is only for private saved data and personal tools.</p><ul><li>Browse the sports board without an account</li><li>Explore public research and sources</li><li>Save private watchlists and research history</li></ul></div><div className="auth-card">{session?<><span className="eyebrow mint">ACCOUNT ACTIVE</span><h2>You’re signed in.</h2><p>{session.user.email}</p><button className="primary full" onClick={()=>supabase.auth.signOut()}>Sign out</button></>:<><div className="auth-switch"><button className={authMode==="signin"?"on":""} onClick={()=>{setAuthMode("signin");setAuthMessage("");}}>Sign in</button><button className={authMode==="signup"?"on":""} onClick={()=>{setAuthMode("signup");setAuthMessage("");}}>Create account</button></div><form onSubmit={submitAuth}><label>Email address<input type="email" required value={email} onChange={e=>setEmail(e.target.value)} autoComplete="email"/></label><label>Password<input type="password" required minLength="12" value={password} onChange={e=>setPassword(e.target.value)} autoComplete={authMode==="signup"?"new-password":"current-password"}/></label><button className="primary full" disabled={authBusy}>{authBusy?"Please wait…":authMode==="signup"?"Create free account":"Sign in"}</button></form>{authMessage&&<div className="notice">{authMessage}</div>}<small>Use at least 12 characters for a new password. Email confirmation may be required.</small></>}</div></section>}
      <footer>AI Research Predictions <span>Research tool only · Not financial advice · No real-money execution</span></footer>
    </main>
  </div>;
}
function Metric({label,value}){return <div className="metric"><span>{label}</span><b>{value}</b></div>}
function SignInPrompt({onClick}){return <div className="panel"><h3>Private workspace</h3><p>Sign in to save research and access your private tools. Public markets remain available without an account.</p><button className="primary" onClick={onClick}>Sign in / Create account</button></div>}
function PrivateHeader({signed,onLogin,title,desc}){return <section className="page-intro"><span className="eyebrow mint">PRIVATE WORKSPACE</span><h2>{title}</h2><p>{desc}</p>{!signed&&<SignInPrompt onClick={onLogin}/>}</section>}
createRoot(document.getElementById("root")).render(<App/>);
