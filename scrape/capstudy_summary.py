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
     "evidence": ("Uncapped MLB pays players roughly half of revenue, about what the capped leagues guarantee "
                  "by contract (NFL ~48%, NBA 49-51%, NHL 50%); Zimbalist (2010) notes MLB's share 'appears "
                  "to be lower than the three leagues with a salary cap.' Caps fix players' share and limit "
                  "stars' upside, but going without one has not bought MLB players a bigger slice. "
                  "MLB figures are approximate and revenue definitions differ.")},
    {"claim": "Low earners are helped by a minimum salary, not a payroll floor",
     "verdict": "Supported",
     "evidence": (f"In MLB the 10th- and 25th-percentile players earn {mlb_p[10]:.2f}x and {mlb_p[25]:.2f}x "
                  f"the league minimum — the bottom quarter is paid the minimum. "
                  f"{pct(c.near_min['NFL'])} of full-season NFL players and {pct(c.near_min['MLB'])} in MLB earn "
                  f"within 2x the minimum. For them the minimum's level is the binding lever; a team "
                  f"payroll floor can be met by paying a few players more.")},
    {"claim": "A salary cap doesn't improve outcomes for middle-wage players",
     "verdict": "Partly supported",
     "evidence": (f"A cap alone does little: the hard-capped NFL's middle half earns {pct(c.middle['NFL'])} "
                  f"of pay vs {pct(c.middle['MLB'])} in uncapped MLB. The NBA's much larger middle "
                  f"({pct(c.middle['NBA'])}) comes with a MAX salary. And when the NBA raised the max in "
                  f"2017 (supermax), its middle share fell from {pct(early.middle.mean())} to "
                  f"{pct(late.middle.mean())}. It's the ceiling on stars, not the cap, that feeds the middle.")},
    {"claim": "NBA-style max contracts make rosters top-heavy",
     "verdict": "Challenged",
     "evidence": (f"Measured fairly (top 20% of each roster), NBA teams are the LEAST top-heavy: "
                  f"{pct(c.team_top20pct['NBA'])} of payroll vs {pct(c.team_top20pct['NFL'])} (NFL) and "
                  f"{pct(c.team_top20pct['MLB'])} (MLB); the league's top 1% takes the smallest share "
                  f"({pct(c.top1['NBA'])}). The top-heavy look comes from 15-man rosters, where 3 players "
                  f"are a fifth of the team.")},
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
    {"league": "MLB", "share": "Roughly 50%, estimated to be drifting down (approximate; unverified)",
     "basis": "Not guaranteed. Zimbalist, J. Sports Economics (2010): appears lower than the capped leagues"},
]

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
}
with open(os.path.join(OUT, "capstudy_summary.json"), "w") as f:
    json.dump(out, f, indent=1)

for cl in claims:
    print(f"[{cl['verdict']:>16}] {cl['claim']}\n                   {cl['evidence']}\n")
