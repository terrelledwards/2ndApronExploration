# The Second Apron and the Reshaped NBA — Research Plan

**Goal:** Evaluate the effects of the 2023 CBA's second apron on the NBA — player compensation, competitive balance, trade activity, free agency, and cap punitiveness — with comparison to other leagues.

**Deliverables:** Written report + interactive dashboard.

---

## 1. Timeline & treatment definition

- **Pre-period:** 2005-06 through 2022-23 (spans the 2005, 2011, and 2017 CBAs — allows era-vs-era, not just before/after).
- **Transition:** 2023-24 (CBA signed June 2023; apron exists but harshest rules not yet active — expect *anticipation effects*).
- **Post-period:** 2024-25 onward (full second-apron restrictions: no salary aggregation, no cash in trades, frozen picks, no taxpayer MLE, etc.).
- **Key caveat:** ~2-3 post-treatment seasons vs. ~18 pre. All post-apron findings framed as early evidence; distinguish rule effects from anticipation effects.

## 2. Player grouping framework (three axes)

Every player-season gets coded on all three:

**A. Years of experience** (aligned to CBA max-contract eligibility)
- 0-4: rookie scale / early career (cheap-labor pool)
- 5-6: post-rookie, 25% max eligible
- 7-9: 30% max eligible
- 10+: 35% max / supermax eligible

**B. Performance (impact metric)**
- RAPTOR (FiveThirtyEight, historical through 2022-23, archived on GitHub)
- LEBRON (BBall Index, 2009-present, ongoing)
- Calibrate the two on the 2009-2023 overlap; bucket into tiers (e.g., All-NBA level / high starter / starter / rotation / replacement).

**C. Salary as % of cap**
- <5% (minimums, second-rounders)
- 5-15% (MLE / role-player class — the "middle class")
- 15-25% (sub-max starters)
- 25-30% (max)
- 30%+ (supermax)

Crossing B × C gives **surplus value** (production tier minus pay tier) — the currency most questions reduce to. Crossing A × C shows where teams buy their surplus (prediction: apron teams shift toward axis-A group 0-4).

## 3. Workstream 1 (first up): Parity & trade/FA trends

### 3a. Competitive balance
- **Preseason title odds concentration** (HHI / entropy of implied championship probabilities), by season. Best proxy for "how many teams are trying/able to win."
- Standings dispersion: std dev of win%, count of teams within 5 games of play-in.
- Champion & finalist payroll rank + luxury tax status, by season.
- **"Doomed by contracts" test:** define bad-contract position (high payroll, low surplus value, negative-value deals >15% of cap); track those teams' next-3-season win% and odds movement, pre vs. post apron.

### 3b. Trade activity
- Trade counts per league-year, split offseason vs. in-season vs. deadline week.
- Players and salary dollars moved per trade; frequency of salary-aggregation trades (the mechanism the apron bans).
- Number of teams participating in deadline trades; buyers vs. sellers among tax-line teams.
- **Counterfactual module (later flagship):** re-run ~20 landmark trades from 2005-2023 under 2023 rules → legal / legal-but-ruinous / illegal.

### 3c. Free agency timeline
- Days from FA opening to signing, distribution by year.
- Star signings (top salary decile) — do they sign first or last? Has order inverted?
- Extension share: % of big contracts signed as extensions vs. free agency (extensions have been displacing FA — quantify).
- All-NBA player movement rate per season (are more/fewer stars changing teams?).

### ✅ Workstream 3 — DATA + FIRST FINDINGS (2026-07-21)
Source: B-Ref transaction logs (`data/transactions.csv`, 20,604 parsed transactions). Metric files:
`trade_metrics_by_{season,era}.csv`, `fa_metrics_by_{season,era}.csv`, `fa_signing_timeline.csv`.
Builders: `scrape/parse_transactions.py`, `build_trade_metrics.py`, `build_fa_metrics.py`.

**Trades (per-year averages by era — 2005 / 2011 / 2017 / apron CBA):**
- Total trades: 46 → 51 → 55 → **59** — trading is *up*, not frozen, at league level.
- Multi-team (3+) trades: 2.8 → 5.3 → 6.7 → **9.3** — the apron-era workaround for the aggregation ban (route salary through a third team).
- Deadline-week trades: 9 → 10.5 → 16 → **22** — busiest deadlines ever under the apron.
- Salary-aggregation share: steady ~42-49% league-wide (apron bans it only for 2nd-apron teams → next step: isolate those teams).

**Free agency:**
- Signing timing compressed hard: median signing day for big (≥15%-of-cap) contracts fell ~27 days after open (2005 CBA) → **~7 days** (apron). The July 1-2 frenzy is real.
- Star (All-Star-level, impact_tier≥4) movement rate: 12% → 17% → **25%** (2017 empowerment peak) → **14%** (apron). Fewer stars change teams now.
- Caveat: 2011-12 (lockout) and 2020-21 (COVID) excluded from FA timeline — FA opened in Dec/Nov, not July.
- Still TODO: extension-vs-FA share (needs extension flag from B-Ref contract pages).

### ✅ Counterfactual trades + apron-team isolation (2026-07-22)
Builders: `scrape/build_team_payrolls.py`, `build_counterfactuals.py`, `build_apron_team_trades.py`.
Data: `team_payrolls.csv` (630 team-seasons, spend tiers), `counterfactual_trades.csv/.json`,
`apron_team_trades_by_tier_era.csv`, `bigspender_agg_by_season.csv`.

**Counterfactual — 20 landmark trades under 2023 rules.** Spending tiers from payroll/cap ratio
(apron2 ≈ ratio ≥ 1.37, calibrated to the real 2024-25 line). Two lenses:
- **5 of 20 outright illegal** given the acquirer's actual spending (2012 Lakers–Nash & –Howard, 2013 Nets–KG/Pierce, 2021 Nets–Harden, 2023 Suns–Durant) — all done by teams already at 2nd-apron level, killed by the aggregation / no-step-up / no-S&T bans.
- **17 of 20 rely on a mechanism the 2nd apron restricts** (aggregation of 2+, salary step-up, sign-and-trade, cash); **16 of 17 pre-apron landmark deals** used one. The two post-apron deals (Bridges, Luka) use single-salary matching — teams have already adapted. Nuance: the ban doesn't stop team-building broadly; it stops the biggest spenders specifically.

**Apron-team isolation — does the ban change behavior?** Aggregation attributed to the *sending* team (`subject_team`). Big-spender (apron1/apron2) aggregation rate by era: **0.23 → 0.25 → 0.24 → 0.14** — roughly halved under the apron. The pattern inverted: big spenders used to aggregate *more* than the field (0.23 vs 0.19); now they aggregate *least* (0.14 vs 0.20), while unconstrained cheap teams aggregate *most* (0.23). apron2 teams specifically: 0.26 → 0.30 → 0.27 → **0.14**. Direct evidence the ban binds the teams it targets.

## 4. Queued workstreams

**W2 — Compensation shifts:** star share of team payroll over time; middle-class squeeze (count and $ share of 5-15%-of-cap contracts); supermax uptake and outcomes; "should stars take less" reframed as: what discount, if any, changes a team's apron position and title odds.

**W3 — Punitiveness:** all-in cost of an identical payroll (e.g., $220M in 2026 dollars, cap-scaled backward) under 2005 / 2011 / 2017 / 2023 CBAs — dollars *plus* basketball-currency penalties (frozen picks, lost exceptions, no aggregation). Punitiveness index over time.

**W4 — Cross-league comparison:** penalty-currency taxonomy — NBA 2023 (money + basketball penalties), EPL PSR (sporting penalties: point deductions), MLB CBT (money + draft picks), NFL (hard cap). Compare 20-year title concentration (HHI) across leagues against cap hardness.

### ✅ Workstream 4 — DONE (2026-07-22)
Builder: `scrape/build_cross_league.py` → `data/cross_league.json`. Champions verified vs. Wikipedia (last 20 completed seasons per league); payroll ratios from public trackers (each league's own basis).
- **Title concentration (distinct champions / HHI / effective champions):** EPL 5 / 0.29 / 3.4 (Man City 8 titles) · NBA 11 / 0.12 / 8.3 · MLB 13 / 0.095 / 10.5 · NFL 13 / 0.095 / 10.5.
- **Spending inequality (richest/poorest payroll):** NFL 1.2× (hard cap) → NBA 1.5× (apron) → MLB 5.0× (luxury tax) → EPL 8.4× (PSR/no cap). Tracks cap hardness exactly.
- **Key finding:** the two orderings diverge. Spending inequality follows cap hardness, but *balance* does not — MLB (no cap) is as balanced as the NFL (hard cap) because playoff variance breaks the money→title link, while the EPL (no cap, no playoff) is the one league where spending buys titles. **A cap controls spending; league structure controls balance.** The apron places the NBA in the balanced cluster.
- Dashboard: added "Leagues" tab (balance bars, spending-inequality bars, hardness-vs-balance scatter, penalty-currency taxonomy table).

**W5 — Further questions (mini-projects, roughly prioritized):**
1. Draft pick value then vs. now (in $ or replacement-level production) — picks are the currency apron teams have left; expect value inflation.
2. Title window: seasons from a core's first max contract to contention exit; test the "5-year window" hypothesis.
3. Is parity good for the league? Ratings/revenue vs. market size of finalists; big-market-champion seasons vs. league revenue growth.
4. Spending → ticket prices, wins, TV market size (elasticities).
5. Would a higher BRI split change behavior? (modeling exercise, not empirical.)

### ✅ Roster-construction heuristic (2026-07-28) — addresses W5 #2 (title window)
Builder: `scrape/build_roster_archetypes.py` → `player_archetypes.csv`, `team_stages.csv`. Dashboard: "Roster Stage" tab.
- **Six player archetypes** emerged from unsupervised k-means on the pay-vs-production map (season-normalized BPM × %-of-cap × experience): Max Anchor, Young Bargain, Unproven Prospect, Veteran Filler, Fair-Value Starter, Negative-Value. Rule-based labels agree 77% with the clusters. "Overpaid star" = the negative-surplus tail of Max Anchor (39% of them).
- **Six team stages** from roster geometry (best-vs-richest player, star count, net surplus, dead-weight share, core age): Rebuilding · Ascending · Contender · Top-Heavy · Aging · Retooling.
- **Validation:** mean wins by stage — Contender **51.5** > Aging 46.6 > Top-Heavy 40.3 > Retooling 39.5 > Ascending 38.2 > Rebuilding **25.9**. And **15 of the last 21 champions** were built as Contenders. below-replacement share correlates −0.59 with wins; star count +0.57; net surplus +0.51.
- **Window & blockers:** the contention window is the Ascending→Contender run; it closes at Top-Heavy/Aging. "Contract blockers" = overpaid Max Anchors (e.g., 2024-25 Suns: Durant/Beal/Booker all ~35% of cap) — exactly the deals the apron makes near-impossible to move, tying back to the "doomed by contracts" test.

### ✅ Cap study: would a salary cap help MLB? (2026-12-03, prompted by the MLB lockout)
Builders: `scrape/capstudy_*.py` → `data/capstudy/` (scored claims in `capstudy_summary.json`). Dashboard: "Cap Debate" tab. Write-up: claude.ai doc *Does a Salary Cap Help? Testing the Case During the MLB Lockout*.
Tests a thesis that a cap mainly helps owners, needn't improve balance, and needn't help players below the stars. Eight claims, scored Supported / Partly supported / Challenged:

| Claim | Verdict | Headline evidence |
|---|---|---|
| A cap isn't guaranteed to improve balance | Supported | NBA (capped) least balanced: Noll-Scully 2.76 vs MLB (uncapped) 1.78. Hard caps nudge it: NHL 2005 1.74 → 1.48 (p = 0.018); NFL 1994 not significant |
| A cap strictly helps owners | Challenged | Caps guarantee players 48-51%; uncapped MLB players fell to an estimated 38-44% by 2014-15 |
| Owners' share grows with each capped CBA | Partly supported | One big cut in 2011-13 (NBA 57% → ~50%, NHL 57% → 50%, NFL ~4 pts like for like), flat or slightly back since; MLB owners gained more without a cap |
| A cap raises franchise values | Challenged | Forbes avg value since 2001: NBA 26x, NFL 11x, MLB 9x, NHL 7x; 3 of 4 cap events trailed MLB's growth |
| A minimum, not a payroll floor, helps low earners | Supported | MLB's bottom quarter is paid 1.00-1.03x the minimum; 47% of NFL players earn within 2x of it |
| A cap doesn't help middle-wage players | Supported | NFL middle half 27% of pay vs MLB 25%; NBA's fell 41% (1991-96) → 30% (2018-26) |
| NBA-style max makes rosters top-heavy | Partly supported | Not league-wide (top 20% of roster: NBA 53% vs 60-61%), but contenders put 58% into their top 3 vs 52% for bottom teams |
| NFL-style (no max) leaves a few rich, most with little | Supported | NFL top 1% takes 8% of pay (most of any league); median player 2.3x the minimum |

- **Round 1 (balance + pay distribution):** four-league standings 1984-2025; unified full-season salary spine (pay ≥ league minimum) for NBA, NFL 2014-25 (OverTheCap via nflverse), MLB 1985-2016 (Lahman); difference-in-differences + placebo years for the NFL-1994 and NHL-2005 hard caps.
- **Round 2 (2026-12-03/04):**
  - *NBA max eras:* NBA salaries extended to 1990-91 (`capstudy_nba_history.py`). The 1996 free-agent boom, not the max, cut the middle (41% → 35%); the 1999 max pulled the top 1% back from its 8.6% peak (1997-98) to ~5%, but the money went to the next 9% (near-max players, 23% → 30%), not the middle; the 2017 supermax pushed the next 9% to 32% and the middle to 30%.
  - *Contenders* (`capstudy_contenders.py`, win% quartiles): NBA contenders' top-3 share 52% (1990s) → 58% (2018-26) vs bottom teams 46% → 52%; only 17% of bottom teams hold a top-2% contract vs 41% of contenders; contenders' payroll edge shrank 1.10x → 1.04x the average. NBA-specific: NFL contenders ≈ bottom teams, MLB contenders *less* top-heavy (they outspend across the roster, 1.17x vs 0.83x).
  - *Owners* (`capstudy_owners.py`, data in `data/capstudy/owners/`, every row sourced + verified flag): players' share by CBA for NFL/NBA/NHL and published MLB estimates; Forbes franchise values 1999-2025 (Rodney Fort's transcriptions); value/revenue multiples rose everywhere (NBA 4.4x → 13.8x, MLB 2.5x → 6.4x). MLB's current 50-50 proposal, after 17-22% overhead deductions, ≈ 39-42% of gross — about today's estimated level.
- **Caveats:** caps arrived inside larger agreements (tests are of the cap *package*); revenue bases differ by league and the NFL changed its base in 2006 and 2011; MLB player salaries stop at 2016 (no complete public source after); franchise values are Forbes estimates, not sale prices; NHL player salaries not covered.

## 5. Data sources — verified 2026-07-16

| Data | Source | Status |
|---|---|---|
| Current contracts, payrolls, cap history | Basketball-Reference /contracts/ | ✅ Works — clean tables, 6 yrs forward per team |
| Transactions (trades, signings, waivers, **dated**) | Basketball-Reference /leagues/NBA_YYYY_transactions.html | ✅ Works — full log incl. pick details; covers trade counts AND FA signing dates |
| Impact metric (1977–2023) | RAPTOR archive, 538 GitHub (raw CSVs) | ✅ Works — player-season, WAR included, keyed to B-Ref player IDs |
| Impact metric (2023–present) | LEBRON (BBall Index) | ⚠️ Data lives in JS app (fanspo embed) — needs browser scrape or manual export. **Fallback: B-Ref BPM/VORP** (fully accessible, covers all seasons) |
| Preseason title odds (decades back) | covers.com/sportsoddshistory (nba-main per season) | ✅ Works — per-season Finals futures + win totals + playoff series prices |
| Historical player salaries by season | ~~HoopsHype / Spotrac~~ → **B-Ref team-season salary tables** | ✅ **COLLECTED 2026-07-20** — HoopsHype/Spotrac confirmed blocked; instead scraped the `salaries2` table from every team-season page (30 teams × 21 seasons, 12,186 player-seasons), keyed to B-Ref player IDs. See `data/` + `scrape/`. |
| Stats, standings, playoffs, awards | Basketball-Reference | ✅ Works |
| stats.nba.com (nba_api) | NBA official | ❌ Times out from this environment; not needed (B-Ref covers it) |
| CBA rules ground truth | Larry Coon's CBA FAQ (cbafaq.com) | Untested; static site, low risk |
| Other leagues | PSR docs, MLB CBT history, OverTheCap | ✅ Used in W4 + cap study |
| MLB salaries + standings (cap study) | Lahman database (CRAN `Lahman` package, read with pyreadr) | ✅ Salaries 1985-2016 only. B-Ref MLB salaries rejected: payroll URLs redirect to current contracts; 2025 player pages cover 543 of 1,470 players |
| NFL salaries (cap study) | OverTheCap cap numbers via nflverse `historical_contracts.parquet` | ✅ Complete 2014-25. One row per *contract* repeating full history: dedupe on `otc_id` first |
| NFL standings (cap study) | Wikipedia season pages, validated vs nflverse games | ✅ Pro-Football-Reference returns 403 to scripts |
| NHL standings (cap study) | Hockey-Reference | ✅ |
| CBA revenue splits, franchise values (cap study) | Coon's CBA FAQ, NHL CBA FAQ, Vrooman (2012), BLS MLR, Forbes via Rodney Fort's Sports Business Data | ✅ `data/capstudy/owners/`; Sportico history tables blocked automated access |

**~~Biggest gap~~ (RESOLVED 2026-07-20):** league-wide historical salary-by-season table is now built. Solved via option (b)-adjacent: B-Ref *team-season* pages (not per-player) — one `salaries2` table each, ~650 throttled+cached requests. Outputs:
- `data/salaries_by_season.csv` — raw team × season × player × salary (12,186 rows)
- `data/team_player_salaries.csv` — raw + `pct_of_cap` (per team-season-player)
- `data/player_season_salaries.csv` — **one row per player-season** (mid-season trades summed), with `n_teams`, `teams`, `salary_cap`, `pct_of_cap` (11,178 rows, 2,331 players)
- `data/salary_cap_history.csv` — league cap by season (nominal + partial inflation-adjusted)

Validated against known values (Kobe $30.5M/2013-14, Curry $59.6M/2025-26, GSW $206.8M top payroll 2023-24). Caveats: ~4.6% of rows have undisclosed salary (two-way/10-day — kept as NaN, flagged); recent team tables are transaction-inclusive (waived/dead-money + call-ups → ~24 entries/team) — correct for cap analysis, filter on disclosed salary for pure roster counts.
~~Remaining spine columns still to add~~ **(DONE 2026-07-21):** axis A (experience) + axis B (impact) now joined on `player_id`:
- `data/experience_by_season.csv` — years of experience (from cached team roster tables, zero new requests) + CBA-eligibility buckets.
- `data/advanced_by_season.csv` — BPM/OBPM/DBPM, VORP, WS, PER, USG%, MP (21 season pages). Chosen over RAPTOR because it covers the post-apron seasons (2024-25+) the RAPTOR archive lacks, consistently across all 21 seasons.
- `data/player_season_spine.csv` — **the full spine**: pay (axis C) × experience (A) × impact (B), with ordinal pay/impact tiers and `surplus_value = impact_tier − pay_tier`. Validated: 2024-25 top bargains = Wembanyama/Şengün/J.Williams (young + cheap + elite); top overpays = Beal/George/Booker (max $ + low BPM). Tier thresholds documented in `scrape/build_full_spine.py`.

## 6. Dashboard concept

One page per workstream: parity (odds concentration timeline), trades (volume + type by year), FA (signing-date distributions), compensation (surplus-value scatter: pay% vs. impact tier, animated by season), punitiveness (payroll cost across CBAs). Report narrates; dashboard lets readers explore.

## 7. Next steps (updated 2026-12-04)

~~1. Verify data availability~~ · ~~2. Build the player-season spine~~ · ~~3. First parity metrics~~ — all done (see ✅ sections above).

Open items:
1. **W3 punitiveness index** (all-in cost of an identical payroll under each CBA) — not started.
1b. **W2 compensation remainder:** the surplus map and stars' share of the cap are on the Compensation tab, and the middle-class squeeze is now covered by the cap study; supermax uptake/outcomes and "should stars take less" remain.
2. **Extension-vs-FA share** (needs an extension flag from B-Ref contract pages).
3. **Cap study follow-ups:** MLB pay shape after 2016 if a complete public salary source appears (would test the 2022 minimum raise to $700K); NHL player salaries; re-check the Sportico value history and the NYT 48.8% NFL figure, which couldn't be opened automatically; update when MLB's lockout settles on actual CBA terms.
4. **W5 mini-projects** 1, 3, 4, 5 (draft pick value, is parity good for the league, spending elasticities, BRI split modeling).
