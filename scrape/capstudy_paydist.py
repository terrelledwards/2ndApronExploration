"""Cap study — does a cap help lower- and middle-wage players?

Population: full-season player-seasons (pay >= league minimum) from salaries_all.csv.
All measures are scale-free so leagues with different pay levels and roster sizes compare:

  League-wide (per league-year)
    gini              inequality of pay across all players (0 = equal, 1 = one player gets all)
    top1 / top10      share of all player pay going to the top 1% / 10% of earners
    middle            share going to the middle half (players ranked 25th-75th percentile)
    bottom50          share going to the bottom half
    p50_to_mean       median salary / mean salary (how "typical" the average is)
    median_to_min     median salary / league minimum (how far the typical player sits above the floor)
    near_min          share of players paid <= 2x the lowest league minimum ("minimum-scale" players)

  Within team (team-seasons averaged per league-year; team rows from each source)
    team_top3         share of a team's payroll going to its 3 highest-paid players
    team_top20pct     share going to the top 20% of its paid players (roster-size neutral)

Windows: common years 2014-2016 (all three leagues have complete player data), NBA vs MLB
2006-2016, and each league's full series (NBA 1991-2026, NFL 2014-25, MLB 1985-2016).

Outputs: data/capstudy/paydist_by_year.csv, data/capstudy/paydist_summary.csv,
         data/capstudy/pay_percentiles.csv (percentile curves for charting)
"""
import os
import numpy as np
import pandas as pd
import pyreadr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "capstudy")
CACHE = os.path.join(ROOT, "scrape", "cache", "capstudy")

allp = pd.read_csv(os.path.join(OUT, "salaries_all.csv"))
MIN = {(r.league, int(r.year)): r.league_min for r in
       allp.drop_duplicates(["league", "year"]).itertuples()}


def gini(x):
    x = np.sort(np.asarray(x, dtype=float))
    n = len(x)
    return (2 * np.arange(1, n + 1) - n - 1).dot(x) / (n * x.sum())


def shares(x):
    x = np.sort(np.asarray(x, dtype=float))[::-1]          # descending
    n, tot = len(x), x.sum()
    top = lambda q: x[: max(1, int(round(n * q)))].sum() / tot
    asc = x[::-1]
    mid = asc[int(n * .25): int(n * .75)].sum() / tot
    bot = asc[: n // 2].sum() / tot
    return top(.01), top(.10), mid, bot


rows = []
for (lg, y), g in allp.groupby(["league", "year"]):
    s = g.salary.values
    t1, t10, mid, bot = shares(s)
    mn = MIN[(lg, y)]
    rows.append({"league": lg, "year": int(y), "players": len(s), "mean": s.mean(),
                 "median": np.median(s), "gini": gini(s), "top1": t1, "top10": t10,
                 "middle": mid, "bottom50": bot, "p50_to_mean": np.median(s) / s.mean(),
                 "median_to_min": np.median(s) / mn, "near_min": (s <= 2 * mn).mean()})
ly = pd.DataFrame(rows)

# ---------------- within-team concentration ----------------
team_rows = []
nba = pd.read_csv(os.path.join(DATA, "team_player_salaries.csv"))
hist = os.path.join(OUT, "nba_salaries_1991_2005.csv")          # 1990-91..2004-05 history
if os.path.exists(hist):
    nba = pd.concat([pd.read_csv(hist), nba], ignore_index=True)
nba = nba.dropna(subset=["salary"])
nba["year"] = nba.season_end.astype(int)
team_rows.append(nba.assign(league="NBA")[["league", "year", "team", "salary"]])
lah = os.path.join(CACHE, "lahman", "x", "Lahman", "data")
ml = list(pyreadr.read_r(os.path.join(lah, "Salaries.RData")).values())[0]
team_rows.append(pd.DataFrame({"league": "MLB", "year": ml.yearID.astype(int),
                               "team": ml.teamID.astype(str), "salary": ml.salary}))
nflc = pd.read_parquet(os.path.join(CACHE, "nfl", "historical_contracts.parquet"),
                       columns=["otc_id", "season_history"]).drop_duplicates("otc_id")  # 1 row/contract -> 1/player
nr = [(oid, int(e["year"]), e["team"], e["cap_number"] * 1e6)
      for oid, sh in zip(nflc.otc_id, nflc.season_history) if sh is not None for e in sh
      if str(e.get("year", "")).isdigit() and (e.get("cap_number") or 0) > 0 and e.get("team")]
nft = pd.DataFrame(nr, columns=["pid", "year", "team", "salary"]).drop_duplicates(["pid", "year", "team"])
team_rows.append(nft.drop(columns="pid").assign(league="NFL"))
tr = pd.concat(team_rows, ignore_index=True)
tr["mn"] = [MIN.get((l, y)) for l, y in zip(tr.league, tr.year)]
tr = tr[tr.mn.notna() & (tr.salary >= tr.mn)]


def team_conc(g):
    x = np.sort(g.salary.values)[::-1]
    k = max(1, int(round(len(x) * .2)))
    return pd.Series({"team_top3": x[:3].sum() / x.sum(), "team_top20pct": x[:k].sum() / x.sum(),
                      "roster_paid": len(x)})


tc = (tr.groupby(["league", "year", "team"]).apply(team_conc, include_groups=False)
        .groupby(["league", "year"]).mean().reset_index())
ly = ly.merge(tc, on=["league", "year"], how="left")
ly.to_csv(os.path.join(OUT, "paydist_by_year.csv"), index=False, float_format="%.4f")

# ---------------- summaries ----------------
METRICS = ["players", "roster_paid", "gini", "top1", "top10", "middle", "bottom50",
           "p50_to_mean", "median_to_min", "near_min", "team_top3", "team_top20pct"]
win = {"common 2014-16": (2014, 2016), "NBA vs MLB 2006-16": (2006, 2016),
       "full series": (1900, 2100)}
srows = []
for wname, (a, b) in win.items():
    for lg, g in ly[ly.year.between(a, b)].groupby("league"):
        if wname == "NBA vs MLB 2006-16" and lg == "NFL":
            continue
        r = {"window": wname, "league": lg, "years": f"{g.year.min()}-{g.year.max()}"}
        r.update(g[METRICS].mean().round(3).to_dict())
        srows.append(r)
sm = pd.DataFrame(srows)
sm.to_csv(os.path.join(OUT, "paydist_summary.csv"), index=False)

# percentile curves (salary at each percentile as a multiple of league minimum), common window
pc = []
for (lg, y), g in allp[allp.year.between(2014, 2016)].groupby(["league", "year"]):
    for q in range(5, 100, 5):
        pc.append({"league": lg, "year": y, "pct": q, "x_min": np.percentile(g.salary, q) / MIN[(lg, y)],
                   "x_mean": np.percentile(g.salary, q) / g.salary.mean()})
pcd = pd.DataFrame(pc).groupby(["league", "pct"])[["x_min", "x_mean"]].mean().round(3).reset_index()
pcd.to_csv(os.path.join(OUT, "pay_percentiles.csv"), index=False)

pd.set_option("display.width", 240)
print(sm.set_index(["window", "league"]).to_string())
print("\nSalary at percentile, as a multiple of the league minimum (2014-16 avg):")
print(pcd.pivot(index="pct", columns="league", values="x_min").loc[[10, 25, 50, 75, 90, 95]].to_string())
