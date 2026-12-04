"""Cap study — are CONTENDERS top-heavy? (Does the league average hide it?)

Hypothesis (user): league-wide averages understate how top-heavy NBA rosters are, because
teams not competing for a title carry cap room and no top player, so they pay less at the top.
Test: split each league-season's teams into quartiles by win% and compare how concentrated
each tier's payroll is, within and across leagues.

Team-season measures (full-season players only: pay >= league minimum)
  payroll_rel     team payroll / league-season average team payroll
  top1 / top3     share of team payroll going to its 1 / 3 highest-paid players
  top20pct        share going to the top 20% of its paid players (roster-size neutral)
  stars           players paid in the league-wide top 2% of salaries that season
Tiers by win%, within league-season: Contender = top quartile, Bottom = bottom quartile.

Data: NBA team cap sheets (2005-06+, plus 1990-91..2004-05 if capstudy_nba_history.py has
run), NFL OverTheCap cap numbers 2014-25, MLB Lahman 1985-2016; standings from capstudy/.
Outputs: data/capstudy/contender_teams.csv, data/capstudy/contender_summary.csv
"""
import os
import numpy as np
import pandas as pd
import pyreadr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "capstudy")
CACHE = os.path.join(ROOT, "scrape", "cache", "capstudy")
LAH = os.path.join(CACHE, "lahman", "x", "Lahman", "data")

mins = pd.read_csv(os.path.join(OUT, "salaries_all.csv")).drop_duplicates(["league", "year"])
MIN = {(r.league, int(r.year)): r.league_min for r in mins.itertuples()}   # incl. NBA 1991-2005

# ---------------- team payroll rows: (league, year, team, salary) ----------------
rows = []
nba = pd.read_csv(os.path.join(DATA, "team_player_salaries.csv"))
hist = os.path.join(OUT, "nba_salaries_1991_2005.csv")
if os.path.exists(hist):
    nba = pd.concat([pd.read_csv(hist), nba], ignore_index=True)
nba = nba.dropna(subset=["salary"])
rows.append(pd.DataFrame({"league": "NBA", "year": nba.season_end.astype(int),
                          "team": nba.team, "salary": nba.salary}))
ml = list(pyreadr.read_r(os.path.join(LAH, "Salaries.RData")).values())[0]
rows.append(pd.DataFrame({"league": "MLB", "year": ml.yearID.astype(int),
                          "team": ml.teamID.astype(str), "salary": ml.salary}))
WAS = {"Commanders", "Redskins", "Washington"}
nflc = pd.read_parquet(os.path.join(CACHE, "nfl", "historical_contracts.parquet"),
                       columns=["otc_id", "season_history"]).drop_duplicates("otc_id")
nr = [(oid, int(e["year"]), "WAS" if e["team"] in WAS else e["team"], e["cap_number"] * 1e6)
      for oid, sh in zip(nflc.otc_id, nflc.season_history) if sh is not None for e in sh
      if str(e.get("year", "")).isdigit() and 2014 <= int(e["year"]) <= 2025
      and (e.get("cap_number") or 0) > 0 and e.get("team")]
nft = pd.DataFrame(nr, columns=["pid", "year", "team", "salary"]).drop_duplicates(["pid", "year", "team"])
rows.append(nft.drop(columns="pid").assign(league="NFL"))
tr = pd.concat(rows, ignore_index=True)
tr["mn"] = [MIN.get((l, y)) for l, y in zip(tr.league, tr.year)]
tr = tr[tr.mn.notna() & (tr.salary >= tr.mn)]
tr["p98"] = tr.groupby(["league", "year"]).salary.transform(lambda s: s.quantile(.98))

# ---------------- standings: (league, year, team, win_pct) ----------------
sn = pd.read_csv(os.path.join(OUT, "standings_nba.csv"))
st_nba = pd.DataFrame({"league": "NBA", "year": sn.season, "team": sn.team, "wp": sn.w / (sn.w + sn.l)})
sf = pd.read_csv(os.path.join(OUT, "standings_nfl.csv"))
sf_key = sf.team.map(lambda t: "WAS" if t.startswith("Washington") else t.split()[-1])
st_nfl = pd.DataFrame({"league": "NFL", "year": sf.season, "team": sf_key,
                       "wp": (sf.w + .5 * sf.t) / (sf.w + sf.l + sf.t)})
tm = list(pyreadr.read_r(os.path.join(LAH, "Teams.RData")).values())[0]
st_mlb = pd.DataFrame({"league": "MLB", "year": tm.yearID.astype(int), "team": tm.teamID.astype(str),
                       "wp": tm.W / (tm.W + tm.L)})
st = pd.concat([st_nba, st_nfl, st_mlb], ignore_index=True)


def conc(g):
    x = np.sort(g.salary.values)[::-1]
    k = max(1, int(round(len(x) * .2)))
    return pd.Series({"payroll": x.sum(), "n_paid": len(x), "top1": x[0] / x.sum(),
                      "top3": x[:3].sum() / x.sum(), "top20pct": x[:k].sum() / x.sum(),
                      "stars": int((g.salary >= g.p98).sum())})


tc = tr.groupby(["league", "year", "team"]).apply(conc, include_groups=False).reset_index()
tc = tc.merge(st, on=["league", "year", "team"], how="inner")
tc["payroll_rel"] = tc.payroll / tc.groupby(["league", "year"]).payroll.transform("mean")
tc["wp_rank"] = tc.groupby(["league", "year"]).wp.rank(pct=True)
tc["tier"] = np.select([tc.wp_rank > .75, tc.wp_rank <= .25], ["Contender", "Bottom"], "Middle")


def nba_era(y):
    return ("1991-99: no max" if y <= 1999 else "2000-05: first max" if y <= 2005 else
            "2006-17" if y <= 2017 else "2018-26: supermax")


tc["era"] = np.where(tc.league == "NBA", tc.year.map(nba_era), "")
tc.to_csv(os.path.join(OUT, "contender_teams.csv"), index=False, float_format="%.4f")

M = ["payroll_rel", "top1", "top3", "top20pct", "stars", "n_paid"]
agg = lambda d: d.groupby("tier")[M].mean().reindex(["Contender", "Middle", "Bottom"])
summ = []
common = {"NBA": (2006, 2026), "NFL": (2014, 2025), "MLB": (1985, 2016)}
for lg, (a, b) in common.items():
    g = tc[(tc.league == lg) & tc.year.between(a, b)]
    for tier, r in agg(g).iterrows():
        summ.append({"league": lg, "window": f"{a}-{b}", "tier": tier, **r.round(3).to_dict(),
                     "share_with_star": round((g[g.tier == tier].stars > 0).mean(), 3),
                     "team_seasons": int((g.tier == tier).sum())})
for era, g in tc[tc.league == "NBA"].groupby("era"):
    for tier, r in agg(g).iterrows():
        summ.append({"league": "NBA", "window": era, "tier": tier, **r.round(3).to_dict(),
                     "share_with_star": round((g[g.tier == tier].stars > 0).mean(), 3),
                     "team_seasons": int((g.tier == tier).sum())})
sm = pd.DataFrame(summ)
sm.to_csv(os.path.join(OUT, "contender_summary.csv"), index=False)

pd.set_option("display.width", 220)
print("matched team-seasons:", tc.groupby("league").size().to_dict())
print(sm[sm.window.isin(["2006-2026", "2014-2025", "1985-2016"])]
      .set_index(["league", "tier"]).drop(columns="window").to_string())
c = tc[tc.tier == "Contender"]
print("\nCorrelation of win% with roster concentration (top 20% share), by league:")
print(tc.groupby("league").apply(lambda d: round(d.wp.corr(d.top20pct), 3), include_groups=False).to_string())
