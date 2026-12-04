"""Cap study — the owners' side: revenue share across CBAs, and franchise values.

Tests two versions of "a cap helps owners":
  1. Owners' share of revenue grows as capped leagues sign successive CBAs.
  2. A cap helps owners by raising franchise values.
The uncapped league (MLB) is the control for both.

Inputs (compiled from published sources; every row carries a source_url, a verified flag
and notes on the revenue definition — see data/capstudy/owners/):
  player_share_by_cba.csv  players' share of revenue written into each CBA (NFL/NBA/NHL);
                           published estimates for MLB, which has no contractual share
  franchise_values.csv     average team value by league-year: Forbes lists as transcribed
                           by Rodney Fort (Sports Business Data), plus Sportico/CNBC rows
  league_revenue.csv       league revenue (mostly the sum of Forbes team revenue estimates)

Outputs: data/capstudy/owners/values_index.csv   Forbes average value, indexed to 2001
         data/capstudy/owners/value_events.csv   value growth after each cap event vs MLB
         data/capstudy/owners/value_multiples.csv  average value / average team revenue
"""
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OWN = os.path.join(ROOT, "data", "capstudy", "owners")

fv = pd.read_csv(os.path.join(OWN, "franchise_values.csv"))
fv["series"] = fv.notes.str.extract(r"SERIES=(\w+)", expand=False)
fb = fv[(fv.series == "Forbes") & fv.avg_value_usd_m.notna()].copy()

# ---- 1. value growth, indexed to 2001 (Forbes only; one consistent series per league) ----
base = fb[fb.year == 2001].set_index("league").avg_value_usd_m
fb["index_2001"] = fb.avg_value_usd_m / fb.league.map(base)
fb[["league", "year", "avg_value_usd_m", "median_value_usd_m", "index_2001", "verified"]] \
    .sort_values(["league", "year"]).to_csv(os.path.join(OWN, "values_index.csv"),
                                            index=False, float_format="%.3f")
V = fb.set_index(["league", "year"]).avg_value_usd_m
last = fb.groupby("league").year.max()
growth = {lg: {"from": 2001, "to": int(last[lg]), "x": V[lg, last[lg]] / V[lg, 2001],
               "cagr": (V[lg, last[lg]] / V[lg, 2001]) ** (1 / (last[lg] - 2001)) - 1}
          for lg in ["NBA", "NFL", "MLB", "NHL"]}

# ---- 2. event windows: value growth over the two lists after a cap change, vs MLB ----
# Labels are roughly the calendar year of publication (see notes), so (pre, post) pairs
# straddle each agreement. The NHL has no 2006 list (Forbes skipped the lockout year).
EVENTS = [("NHL hard cap (2005)", "NHL", 2005, 2007),
          ("NBA 2011 CBA", "NBA", 2011, 2013),
          ("NFL 2011 CBA", "NFL", 2011, 2013),
          ("NHL 2013 CBA (50/50)", "NHL", 2012, 2014)]
ev = []
for name, lg, a, b in EVENTS:
    g = V[lg, b] / V[lg, a] - 1
    m = V["MLB", b] / V["MLB", a] - 1
    ev.append({"event": name, "league": lg, "pre_list": a, "post_list": b,
               "value_pre": V[lg, a], "value_post": V[lg, b], "growth": g,
               "mlb_growth": m, "excess_vs_mlb": g - m})
ev = pd.DataFrame(ev)
ev.to_csv(os.path.join(OWN, "value_events.csv"), index=False, float_format="%.4f")

# ---- 3. value / revenue multiple (both from the same Forbes list) ----
rv = pd.read_csv(os.path.join(OWN, "league_revenue.csv"))
rv["vlabel"] = pd.to_numeric(rv.notes.str.extract(r"valuation label (\d{4})", expand=False))
rv["n"] = pd.to_numeric(rv.notes.str.extract(r"summed over (\d+) teams", expand=False))
rv = rv.dropna(subset=["vlabel", "n"])
rv["rev_per_team_m"] = rv.revenue_usd_b * 1000 / rv.n
mu = rv.merge(fb, left_on=["league", "vlabel"], right_on=["league", "year"], suffixes=("_rev", ""))
mu["multiple"] = mu.avg_value_usd_m / mu.rev_per_team_m
mu = mu[["league", "year", "avg_value_usd_m", "rev_per_team_m", "multiple"]].sort_values(["league", "year"])
mu.to_csv(os.path.join(OWN, "value_multiples.csv"), index=False, float_format="%.2f")

# ---- 4. players' share by CBA ----
ps = pd.read_csv(os.path.join(OWN, "player_share_by_cba.csv"))
yr = lambda s: int(str(s)[:4]) + (1 if "-" in str(s) else 0)       # '2011-12' -> 2012
ps["y0"], ps["y1"] = ps.first_season.map(yr), ps.last_season.map(yr)
ps["mid"] = ps[["player_share_low_pct", "player_share_high_pct"]].mean(axis=1)

pd.set_option("display.width", 200)
print("Forbes average franchise value, growth from 2001:")
for lg, g in growth.items():
    print(f"  {lg}: {g['x']:.1f}x by {g['to']} ({g['cagr'] * 100:.1f}%/yr)")
print("\nValue growth after cap events vs uncapped MLB over the same lists:")
print(ev[["event", "pre_list", "post_list", "growth", "mlb_growth", "excess_vs_mlb"]].round(3).to_string(index=False))
print("\nValue / revenue multiple (first and last matched list):")
print(mu.groupby("league").agg(first=("year", "min"), m_first=("multiple", "first"),
                               last=("year", "max"), m_last=("multiple", "last")).round(1).to_string())
print("\nPlayers' share by CBA (midpoint of contract range):")
print(ps[["league", "cba_label", "y0", "y1", "player_share_low_pct", "player_share_high_pct", "mid"]].to_string(index=False))
