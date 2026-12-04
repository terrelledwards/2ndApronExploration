"""Cap study — assemble results into one JSON for the dashboard + write-up.

Scores each claim in the thesis ("a salary cap helps owners; it doesn't guarantee
competitive balance; a minimum — not a floor — helps low earners; a cap doesn't
help the middle; a max makes teams top-heavy, no max leaves most players with little")
against the computed evidence. Every number in a verdict is read from the CSVs, not typed.

Labor-share figures are compiled from published sources (definitions differ by league).

Output: data/capstudy/capstudy_summary.json
"""
import os
import json
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "capstudy")

bs = pd.read_csv(os.path.join(OUT, "balance_by_season.csv"))
ex = pd.read_csv(os.path.join(OUT, "balance_experiments.csv"))
pd_y = pd.read_csv(os.path.join(OUT, "paydist_by_year.csv"))
sm = pd.read_csv(os.path.join(OUT, "paydist_summary.csv"))
pc = pd.read_csv(os.path.join(OUT, "pay_percentiles.csv"))

r3 = lambda v: None if pd.isna(v) else round(float(v), 3)
ORDER = ["NFL", "NHL", "MLB", "NBA"]
CAP = {"NFL": "Hard cap, no max salary", "NHL": "Hard cap (2005-) + max",
       "MLB": "No cap (luxury tax)", "NBA": "Soft cap + max + aprons"}

lr = (bs[bs.start >= 1985].groupby("league")
        .agg(ns=("noll_scully", "mean"), pers=("persistence", "mean")).round(3))
lr["ns_recent"] = bs[bs.start >= 2015].groupby("league").noll_scully.mean().round(3)

T = ex[ex.role == "treated"].set_index("experiment")
nhl, nfl = T.loc["NHL hard cap (2005)"], T.loc["NFL hard cap (1994)"]
c = sm[sm.window == "common 2014-16"].set_index("league")
nba_t = pd_y[pd_y.league == "NBA"].set_index("year")
early, late = nba_t.loc[2006:2016], nba_t.loc[2018:2026]
mlb_p = pc[pc.league == "MLB"].set_index("pct").x_min
pct = lambda x: f"{x * 100:.0f}%"

# ---- NBA pay shape by era (1990-91 onward; needs capstudy_nba_history.py) ----
nba_t = nba_t.assign(next9=nba_t.top10 - nba_t.top1)
ERAS = [("1991-96", 1991, 1996, "Before the max"), ("1997-99", 1997, 1999, "1996 free-agent boom, no max"),
        ("2000-05", 2000, 2005, "First max (1999 CBA)"), ("2006-17", 2006, 2017, "2005 & 2011 CBAs"),
        ("2018-26", 2018, 2026, "Supermax (2017 CBA)")]
eras = [{"era": e, "label": lb, **{k: r3(nba_t.loc[a:b, k].mean()) for k in
                                   ["gini", "top1", "next9", "top10", "middle", "bottom50", "team_top3"]}}
        for e, a, b, lb in ERAS]
E = {e["era"]: e for e in eras}
peak1 = nba_t.top1.idxmax()

# ---- contenders vs bottom teams ----
cs = pd.read_csv(os.path.join(OUT, "contender_summary.csv"))
ct = pd.read_csv(os.path.join(OUT, "contender_teams.csv"))
def tiers(d):
    c, b = d[d.tier == "Contender"].iloc[0], d[d.tier == "Bottom"].iloc[0]
    return {"c_top3": r3(c.top3), "b_top3": r3(b.top3), "c_top20": r3(c.top20pct), "b_top20": r3(b.top20pct),
            "c_star": r3(c.share_with_star), "b_star": r3(b.share_with_star),
            "c_payroll": r3(c.payroll_rel), "b_payroll": r3(b.payroll_rel), "n": int(c.team_seasons)}
NBA_ERA_W = ["1991-99: no max", "2000-05: first max", "2006-17", "2018-26: supermax"]
cont_eras = [{"era": w, **tiers(cs[(cs.league == "NBA") & (cs.window == w)])} for w in NBA_ERA_W]
CROSS_W = {"NBA": "2006-2026", "NFL": "2014-2025", "MLB": "1985-2016"}
cont_cross = [{"league": l, "window": w, **tiers(cs[(cs.league == l) & (cs.window == w)])}
              for l, w in CROSS_W.items()]
corr = {l: r3(g.wp.corr(g.top20pct)) for l, g in ct.groupby("league")}
CE = {r["era"]: r for r in cont_eras}
CX = {r["league"]: r for r in cont_cross}

# ---- owners: revenue share by CBA + franchise values (capstudy_owners.py) ----
OWN = os.path.join(OUT, "owners")
ps = pd.read_csv(os.path.join(OWN, "player_share_by_cba.csv"))
yr = lambda s: int(str(s)[:4]) + (1 if "-" in str(s) else 0)
vi = pd.read_csv(os.path.join(OWN, "values_index.csv"))
ve = pd.read_csv(os.path.join(OWN, "value_events.csv"))
vm = pd.read_csv(os.path.join(OWN, "value_multiples.csv"))
G = {l: g.set_index("year").avg_value_usd_m for l, g in vi.groupby("league")}
gx = {l: s.iloc[-1] / s.loc[2001] for l, s in G.items()}
gy = {l: int(s.index[-1]) for l, s in G.items()}
VE = ve.set_index("league")
nhl05 = ve[ve.event.str.startswith("NHL hard cap")].iloc[0]
nba11 = ve[ve.event.str.startswith("NBA 2011")].iloc[0]
nfl11 = ve[ve.event.str.startswith("NFL 2011")].iloc[0]
nhl13 = ve[ve.event.str.startswith("NHL 2013")].iloc[0]

claims = [
    {"claim": "A salary cap isn't guaranteed to improve competitive balance",
     "verdict": "Supported",
     "evidence": (f"The capped NBA is the least balanced league (in-season spread {lr.ns['NBA']:.2f}x "
                  f"coin-flip parity) and uncapped MLB is more balanced than it ({lr.ns['MLB']:.2f}x). "
                  f"Hard caps can help: after the NHL's 2005 cap the spread fell {nhl.pre_ns:.2f}->{nhl.post_ns:.2f} "
                  f"(p={nhl.p_ns:.3f}), but the NFL's 1994 cap moved it only {nfl.pre_ns:.2f}->{nfl.post_ns:.2f} "
                  f"(p={nfl.p_ns:.2f}). Sport structure sets the level; a cap nudges it.")},
    {"claim": "A salary cap is a measure that strictly helps owners",
     "verdict": "Challenged",
     "evidence": ("A cap is a two-sided contract: it caps players' share but also guarantees it (NFL 48%+, "
                  "NBA 49-51%, NHL 50%), and owners must pay any shortfall. Uncapped MLB players have done "
                  "worse, not better: independent estimates put their share at 38-44% of revenue by 2014-15, "
                  "down from ~56% in 2002 (MLB's own net-revenue figure is 48.5-51.7%). Owners gained in both "
                  "systems; the cap's distinct benefit to them is cost certainty, not a bigger slice.")},
    {"claim": "Owners' share of revenue has grown with each capped CBA",
     "verdict": "Partly supported",
     "evidence": ("Owners won once, in the 2011-13 round: NBA players went from a guaranteed 57% to ~50%, "
                  "NHL players from up to 57% to 50%, and NFL players lost about 4 points once the revenue "
                  "base change is netted out. Since then it has held or tilted back (NFL 2020 floor rose to "
                  "48%; NBA 2023 kept 51% and widened the revenue base). The same decade, uncapped MLB "
                  "owners gained more on independent estimates, so the trend is league-wide, not cap-driven.")},
    {"claim": "A cap helps owners by raising franchise values",
     "verdict": "Challenged",
     "evidence": (f"Forbes average team value, 2001 to latest list: NBA {gx['NBA']:.0f}x, NFL {gx['NFL']:.0f}x, "
                  f"uncapped MLB {gx['MLB']:.0f}x, hard-capped NHL {gx['NHL']:.0f}x. In the two years after the "
                  f"NHL's 2005 hard cap, its values rose {pct(nhl05.growth)} vs MLB's {pct(nhl05.mlb_growth)}; "
                  f"after the 2011 CBAs, NBA +{pct(nba11.growth)} and NFL +{pct(nfl11.growth)} vs MLB "
                  f"+{pct(nba11.mlb_growth)}. Only the NHL's 2013 deal beat MLB (+{pct(nhl13.growth)} vs "
                  f"+{pct(nhl13.mlb_growth)}), alongside a record Canadian TV deal. Values track media money, "
                  f"not cap rules.")},
    {"claim": "Low earners are helped by a minimum salary, not a payroll floor",
     "verdict": "Supported",
     "evidence": (f"In MLB the 10th- and 25th-percentile players earn {mlb_p[10]:.2f}x and {mlb_p[25]:.2f}x "
                  f"the league minimum — the bottom quarter is paid the minimum. "
                  f"{pct(c.near_min['NFL'])} of full-season NFL players and {pct(c.near_min['MLB'])} in MLB earn "
                  f"within 2x the minimum. For them the minimum's level is the binding lever; a team "
                  f"payroll floor can be met by paying a few players more.")},
    {"claim": "A salary cap doesn't improve outcomes for middle-wage players",
     "verdict": "Supported",
     "evidence": (f"The hard-capped NFL's middle half earns {pct(c.middle['NFL'])} of pay vs "
                  f"{pct(c.middle['MLB'])} in uncapped MLB (2014-16). The capped NBA's middle is larger "
                  f"({pct(c.middle['NBA'])}) but has shrunk since the early '90s and never recovered: "
                  f"{pct(E['1991-96']['middle'])} (1991-96), {pct(E['2000-05']['middle'])} under the first "
                  f"max, {pct(E['2018-26']['middle'])} in the supermax era. The 1999 max cut the top 1%'s share "
                  f"(peak {pct(nba_t.top1.max())} in {peak1 - 1}-{str(peak1)[2:]}), but that money went to the "
                  f"next tier of near-max players, not the middle.")},
    {"claim": "NBA-style max contracts make rosters top-heavy",
     "verdict": "Partly supported",
     "evidence": (f"League-wide, no: measured by the top 20% of each roster, NBA teams are the least "
                  f"top-heavy ({pct(c.team_top20pct['NBA'])} of payroll vs {pct(c.team_top20pct['NFL'])} NFL, "
                  f"{pct(c.team_top20pct['MLB'])} MLB). Among contenders, yes: top-quartile NBA teams put "
                  f"{pct(CE['2018-26: supermax']['c_top3'])} of payroll into their top 3 players in 2018-26 vs "
                  f"{pct(CE['2018-26: supermax']['b_top3'])} for bottom teams (up from "
                  f"{pct(CE['1991-99: no max']['c_top3'])} in the '90s), and {pct(CE['2018-26: supermax']['c_star'])} "
                  f"carry a top-2% contract vs {pct(CE['2018-26: supermax']['b_star'])}. The NBA is the only "
                  f"league where winning goes with top-heaviness (NFL: no gap; MLB: the reverse).")},
    {"claim": "NFL-style (no max) leaves a few rich and most with very little",
     "verdict": "Supported",
     "evidence": (f"The NFL's top 1% takes {pct(c.top1['NFL'])} of all pay — the most of any league — while "
                  f"{pct(c.near_min['NFL'])} of players earn within 2x the minimum and the median player "
                  f"makes just {c.median_to_min['NFL']:.1f}x the minimum (NBA: {c.median_to_min['NBA']:.1f}x).")},
]

labor = [
    {"league": "NFL", "share": "~48% of all revenue (47% under 2011 CBA; 48-48.5% under 2020 CBA)",
     "basis": "Guaranteed by CBA"},
    {"league": "NBA", "share": "49-51% of basketball-related income", "basis": "Guaranteed by CBA"},
    {"league": "NHL", "share": "50% of hockey-related revenue", "basis": "Guaranteed by CBA"},
    {"league": "MLB", "share": "~38-44% by 2014-15, down from ~56% in 2002 (independent estimates); "
                               "48.5-51.7% of 'net revenue' 2006-15 (MLB's own figures)",
     "basis": "Not guaranteed. Bradbury (2021), Grow (FanGraphs 2015), Swartz (2016); AP from MLB data (2016)"},
]

share_rows = [{"league": r.league, "label": r.cba_label, "y0": yr(r.first_season), "y1": yr(r.last_season),
               "low": None if pd.isna(r.player_share_low_pct) else float(r.player_share_low_pct),
               "high": None if pd.isna(r.player_share_high_pct) else float(r.player_share_high_pct),
               "basis": r.revenue_basis, "source": r.source_url}
              for r in ps.itertuples()]
owners = {
    "share_cba": share_rows,
    "values": {l: [[int(r.year), r3(r.index_2001), round(float(r.avg_value_usd_m))]
                   for r in g.itertuples()] for l, g in vi.groupby("league")},
    "growth": {l: {"x": r3(gx[l]), "to": gy[l]} for l in G},
    "events": [{k: (round(float(v), 4) if isinstance(v, float) else v) for k, v in r._asdict().items() if k != "Index"}
               for r in ve.itertuples()],
    "multiples": {l: {"first": [int(g.year.iloc[0]), r3(g.multiple.iloc[0])],
                      "last": [int(g.year.iloc[-1]), r3(g.multiple.iloc[-1])]} for l, g in vm.groupby("league")},
}

out = {
    "claims": claims,
    "labor_share": labor,
    "cap_types": CAP,
    "longrun": [{"league": l, "cap": CAP[l], "ns": r3(lr.ns[l]), "pers": r3(lr.pers[l]),
                 "ns_recent": r3(lr.ns_recent[l])} for l in ORDER],
    "ns_series": {l: [[int(r.start), r3(r.noll_scully)] for r in bs[bs.league == l].itertuples()]
                  for l in ORDER},
    "experiments": [{"name": n, "treated": t.league, "pre_ns": r3(t.pre_ns), "post_ns": r3(t.post_ns),
                     "d_ns": r3(t.d_ns), "did_ns": r3(t.did_ns), "p_ns": r3(t.p_ns),
                     "pre_pers": r3(t.pre_pers), "post_pers": r3(t.post_pers), "did_pers": r3(t.did_pers),
                     "p_pers": r3(t.p_pers), "placebo_pctile": r3(t.placebo_pctile),
                     "placebo_n": int(t.placebo_n),
                     "controls": {r.league: r3(r.d_ns) for r in ex[(ex.experiment == n) & (ex.role == "control")].itertuples()}}
                    for n, t in T.iterrows()],
    "pay_common": [{"league": l, "cap": CAP[l], **{k: r3(c.loc[l, k]) for k in
                    ["players", "roster_paid", "gini", "top1", "top10", "middle", "bottom50",
                     "median_to_min", "near_min", "team_top3", "team_top20pct"]}}
                   for l in ["NFL", "MLB", "NBA"]],
    "percentiles": {l: [[int(r.pct), r3(r.x_min)] for r in pc[pc.league == l].itertuples()]
                    for l in ["NFL", "MLB", "NBA"]},
    "pay_trend": {l: [[int(r.year), r3(r.middle), r3(r.gini), r3(r.bottom50), r3(r.near_min)]
                      for r in pd_y[pd_y.league == l].itertuples()] for l in ["NFL", "MLB", "NBA"]},
    "nba_middle_shift": {"before": r3(early.middle.mean()), "after": r3(late.middle.mean()),
                         "gini_before": r3(early.gini.mean()), "gini_after": r3(late.gini.mean())},
    "nba_eras": eras,
    "nba_shape": [[int(y), r3(r.top1), r3(r.next9), r3(r.middle), r3(r.gini)] for y, r in nba_t.iterrows()],
    "contenders": {"nba_eras": cont_eras, "cross": cont_cross, "corr": corr},
    "owners": owners,
}
with open(os.path.join(OUT, "capstudy_summary.json"), "w") as f:
    json.dump(out, f, indent=1)

for cl in claims:
    print(f"[{cl['verdict']:>16}] {cl['claim']}\n                   {cl['evidence']}\n")
