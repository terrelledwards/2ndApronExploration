"""Cap study — does a salary cap improve competitive balance?

Measures (per league-season, seasons aligned by START year):
  Noll-Scully (NS)  = SD(win%) / (0.5 / sqrt(games)). 1.0 = what pure coin-flip parity
                      would produce; higher = more spread between good and bad teams.
  Persistence       = correlation of a team's win% with its win% the prior season.
                      Lower = more turnover in who is good (between-season balance).
  win% definitions:  NBA/MLB W/(W+L); NFL (W + T/2)/G; NHL points / (2 * GP).

Natural experiments (difference-in-differences; other leagues are controls):
  NFL hard cap, first season 1994: pre 1984-92 vs post 1994-2002 (1993 = free agency
      without a cap, excluded as a transition year).
  NHL hard cap, first season 2005-06: pre 1995-2003 vs post 2005-2013, plus a 5-season
      robustness window (1999-2003 vs 2005-2009) that holds the loser-point system fixed.
      The 2005 shootout replaced ties (3 points per game instead of 2), which mechanically
      WIDENS points% spread — a bias against finding improved balance after the cap.
Placebo: the same pre/post split applied at every other start year in the treated
league's history; the real cap year's change is ranked against those.

Confounds (stated, not removable): each cap arrived inside a larger CBA — NFL 1993
brought true free agency; NHL 2005 brought revenue sharing and a lower UFA age.

Outputs: data/capstudy/balance_by_season.csv, data/capstudy/balance_experiments.csv
"""
import os
import numpy as np
import pandas as pd
import pyreadr
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "capstudy")
LAH = os.path.join(ROOT, "scrape", "cache", "capstudy", "lahman", "x", "Lahman", "data")

# ---------------- unified standings ----------------
nba = pd.read_csv(os.path.join(OUT, "standings_nba.csv"))
nba = nba.assign(start=nba.season - 1, wp=nba.w / (nba.w + nba.l), g=nba.w + nba.l)
nfl = pd.read_csv(os.path.join(OUT, "standings_nfl.csv"))
nfl = nfl.assign(start=nfl.season, wp=(nfl.w + 0.5 * nfl.t) / (nfl.w + nfl.l + nfl.t),
                 g=nfl.w + nfl.l + nfl.t)
nhl = pd.read_csv(os.path.join(OUT, "standings_nhl.csv"))
nhl = nhl.assign(start=nhl.season - 1, wp=nhl.pts / (2 * nhl.gp), g=nhl.gp)
teams = list(pyreadr.read_r(os.path.join(LAH, "Teams.RData")).values())[0]
mlb = teams[teams.yearID >= 1984].rename(columns={"yearID": "start", "franchID": "team"})
mlb = mlb.assign(league="mlb", wp=mlb.W / (mlb.W + mlb.L), g=mlb.W + mlb.L)

cols = ["league", "start", "team", "wp", "g"]
st = pd.concat([d[cols] for d in (nba, nfl, nhl, mlb)], ignore_index=True)
st["league"] = st.league.str.upper()
st = st[st.start.between(1984, 2025)]

rows = []
for (lg, y), g in st.groupby(["league", "start"]):
    games = g.g.mean()
    ns = g.wp.std(ddof=0) / (0.5 / np.sqrt(games))
    prev = st[(st.league == lg) & (st.start == y - 1)][["team", "wp"]]
    m = g[["team", "wp"]].merge(prev, on="team", suffixes=("", "_prev"))
    pers = m.wp.corr(m.wp_prev) if len(m) >= 10 else np.nan
    rows.append({"league": lg, "start": int(y), "n_teams": len(g), "games": round(games, 1),
                 "noll_scully": round(ns, 3), "persistence": round(pers, 3) if pd.notna(pers) else None})
bs = pd.DataFrame(rows)
bs.to_csv(os.path.join(OUT, "balance_by_season.csv"), index=False)


def window_mean(lg, a, b, col):
    v = bs[(bs.league == lg) & bs.start.between(a, b)][col].dropna()
    return v.mean(), v


EXPS = [
    ("NFL hard cap (1994)", "NFL", (1984, 1992), (1994, 2002)),
    ("NHL hard cap (2005)", "NHL", (1995, 2003), (2005, 2013)),
    ("NHL hard cap (2005), 5-yr", "NHL", (1999, 2003), (2005, 2009)),
]
LEAGUES = ["NBA", "NFL", "NHL", "MLB"]
erows = []
for name, treat, pre, post in EXPS:
    span = pre[1] - pre[0] + 1
    for lg in LEAGUES:
        r = {"experiment": name, "league": lg, "role": "treated" if lg == treat else "control"}
        for col, key in (("noll_scully", "ns"), ("persistence", "pers")):
            a, va = window_mean(lg, *pre, col)
            b, vb = window_mean(lg, *post, col)
            r[f"pre_{key}"], r[f"post_{key}"], r[f"d_{key}"] = round(a, 3), round(b, 3), round(b - a, 3)
            if lg == treat:
                r[f"p_{key}"] = round(stats.ttest_ind(va, vb, equal_var=False).pvalue, 3)
        erows.append(r)
    # placebo: same-length pre/post split at every other start year in the treated league
    ser = bs[bs.league == treat].set_index("start").noll_scully
    real = [x for x in erows if x["experiment"] == name and x["role"] == "treated"][0]["d_ns"]
    pl = []
    for ev in ser.index:
        if abs(ev - post[0]) <= 2:
            continue
        a = ser.loc[ev - span - (post[0] - pre[1] - 1): ev - 1 - (post[0] - pre[1] - 1)]
        b = ser.loc[ev: ev + span - 1]
        if len(a) == span and len(b) == span:
            pl.append(b.mean() - a.mean())
    rank = (np.array(pl) <= real).mean() if pl else np.nan
    for x in erows:
        if x["experiment"] == name and x["role"] == "treated":
            x["placebo_n"], x["placebo_pctile"] = len(pl), round(float(rank), 3)

ex = pd.DataFrame(erows)
for name in ex.experiment.unique():
    e = ex[ex.experiment == name]
    t = e[e.role == "treated"].iloc[0]
    c = e[e.role == "control"]
    ex.loc[e.index[e.role == "treated"], "did_ns"] = round(t.d_ns - c.d_ns.mean(), 3)
    ex.loc[e.index[e.role == "treated"], "did_pers"] = round(t.d_pers - c.d_pers.mean(), 3)
ex.to_csv(os.path.join(OUT, "balance_experiments.csv"), index=False)

pd.set_option("display.width", 220)
print("=== Long-run balance by league (start years 1985-2025) ===")
lr = bs[bs.start >= 1985].groupby("league").agg(noll_scully=("noll_scully", "mean"),
                                                persistence=("persistence", "mean")).round(2)
lr["recent_NS_2015_25"] = bs[bs.start >= 2015].groupby("league").noll_scully.mean().round(2)
print(lr.reindex(["NFL", "MLB", "NHL", "NBA"]).to_string())
print("\n=== Natural experiments (NS: lower = more balanced; persistence: lower = more turnover) ===")
show = ["league", "role", "pre_ns", "post_ns", "d_ns", "pre_pers", "post_pers", "d_pers"]
for name in ex.experiment.unique():
    e = ex[ex.experiment == name]
    t = e[e.role == "treated"].iloc[0]
    print(f"\n{name}")
    print(e[show].to_string(index=False))
    print(f"  DiD (treated minus avg control):  NS {t.did_ns:+.3f}   persistence {t.did_pers:+.3f}")
    print(f"  treated pre-vs-post Welch p:      NS {t.p_ns:.3f}   persistence {t.p_pers:.3f}")
    print(f"  placebo: real NS change is at the {t.placebo_pctile:.0%} percentile of "
          f"{int(t.placebo_n)} fake cap years (low = unusually large drop)")
