"""Cap study — unified player-season salary spine for NBA, NFL, MLB.

Sources
  NBA  data/player_season_salaries.csv (B-Ref cap sheets, 2005-06..2025-26; trades summed)
  NFL  OverTheCap season_history via nflverse (cap number per player-season; complete 2014+)
  MLB  Lahman Salaries 1985-2016  +  data/capstudy/mlb_salaries_2025.csv (B-Ref player pages)

Alignment: `year` = the calendar year the season is identified by in its sport —
NBA 2024-25 -> 2025, NFL 2025 season -> 2025, MLB 2025 -> 2025.

Population rule (applied identically to every league): a player-season counts only
if pay >= that season's lowest league minimum salary. This removes partial-season pay
(10-day contracts, practice squads, mid-season call-ups/cuts) that would otherwise
distort the bottom of each distribution differently. Minimums are from the CBAs and
are checked against the observed data below.

Output: data/capstudy/salaries_all.csv  (league, year, player_id, player, salary,
        salary_cap_basis, league_min)
"""
import os
import pandas as pd
import pyreadr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "capstudy")
CACHE = os.path.join(ROOT, "scrape", "cache", "capstudy")
os.makedirs(OUT, exist_ok=True)

# lowest league minimum salary by season (CBA schedules)
MLB_MIN = {1985: 60000, 1986: 60000, 1987: 62500, 1988: 62500, 1989: 68000, 1990: 100000,
           1991: 100000, 1992: 109000, 1993: 109000, 1994: 109000, 1995: 109000, 1996: 109000,
           1997: 150000, 1998: 170000, 1999: 200000, 2000: 200000, 2001: 200000, 2002: 200000,
           2003: 300000, 2004: 300000, 2005: 316000, 2006: 327000, 2007: 380000, 2008: 390000,
           2009: 400000, 2010: 400000, 2011: 414000, 2012: 480000, 2013: 490000, 2014: 500000,
           2015: 507500, 2016: 507500, 2025: 760000}
NFL_MIN = {2014: 420000, 2015: 435000, 2016: 450000, 2017: 465000, 2018: 480000, 2019: 495000,
           2020: 610000, 2021: 660000, 2022: 705000, 2023: 750000, 2024: 795000, 2025: 840000}
NBA_MIN = {1991: 120000, 1992: 130000, 1993: 140000, 1994: 150000, 1995: 150000, 1996: 225000,
           1997: 247500, 1998: 272250, 1999: 287500, 2000: 301875, 2001: 316969, 2002: 332817,
           2003: 349458, 2004: 366931, 2005: 385277,
           2006: 398762, 2007: 412718, 2008: 427163, 2009: 442114, 2010: 457588, 2011: 473604,
           2012: 473604, 2013: 473604, 2014: 490180, 2015: 507336, 2016: 525093, 2017: 543471,
           2018: 815615, 2019: 838464, 2020: 898310, 2021: 898310, 2022: 925258, 2023: 953011,
           2024: 1119563, 2025: 1157153, 2026: 1272870}

frames = []

# ---- NBA ----
nba = pd.read_csv(os.path.join(DATA, "player_season_salaries.csv"))
nba = nba.dropna(subset=["total_salary"])
nba["year"] = nba.season.str[:4].astype(int) + 1
frames.append(pd.DataFrame({"league": "NBA", "year": nba.year, "player_id": nba.player_id,
                            "player": nba.player, "salary": nba.total_salary}))
# NBA 1990-91..2004-05 (capstudy_nba_history.py): team rows -> one row per player-season
hist = os.path.join(OUT, "nba_salaries_1991_2005.csv")
if os.path.exists(hist):
    h = pd.read_csv(hist).dropna(subset=["salary", "player_id"])
    h = h.groupby(["player_id", "season_end"], as_index=False).agg(player=("player", "first"),
                                                                   salary=("salary", "sum"))
    frames.append(pd.DataFrame({"league": "NBA", "year": h.season_end.astype(int),
                                "player_id": h.player_id, "player": h.player, "salary": h.salary}))

# ---- NFL ----
nfl = pd.read_parquet(os.path.join(CACHE, "nfl", "historical_contracts.parquet"))
# The file has ONE ROW PER CONTRACT and every row repeats the player's full career
# season_history (12,887 players across 53,937 rows). Keep one row per player, then
# de-duplicate player x season x team before summing across teams (cut + re-signed).
nfl = nfl.drop_duplicates("otc_id")
rows = []
for r in nfl.itertuples():
    for e in (r.season_history if r.season_history is not None else []):
        cap = e.get("cap_number") or 0
        yr = str(e.get("year", ""))
        if cap > 0 and yr.isdigit():                   # skip the 'Total' summary row
            rows.append((r.otc_id, r.player, int(yr), e.get("team"), cap * 1e6))
nf = pd.DataFrame(rows, columns=["player_id", "player", "year", "team", "salary"])
nf = nf.drop_duplicates(["player_id", "year", "team"])
nf = nf.groupby(["player_id", "year"], as_index=False).agg(player=("player", "first"),
                                                          salary=("salary", "sum"))
nf = nf[nf.year.between(2014, 2025)]          # complete coverage only
frames.append(nf.assign(league="NFL"))

# ---- MLB ----
lah = os.path.join(CACHE, "lahman", "x", "Lahman", "data")
sal = list(pyreadr.read_r(os.path.join(lah, "Salaries.RData")).values())[0]
ppl = list(pyreadr.read_r(os.path.join(lah, "People.RData")).values())[0]
ppl["player"] = ppl.nameFirst.fillna("") + " " + ppl.nameLast.fillna("")
mlb = (sal.groupby(["playerID", "yearID"], as_index=False).salary.sum()
          .merge(ppl[["playerID", "player"]], on="playerID", how="left"))
mlb = mlb.rename(columns={"playerID": "player_id", "yearID": "year"})
mlb["year"] = mlb.year.astype(int)
frames.append(mlb.assign(league="MLB")[["league", "year", "player_id", "player", "salary"]])
# NOTE: MLB stops at 2016 on purpose. B-Ref's 2025 salary data covers only 543 of 1,470
# players (omits pre-arbitration minimum earners; median $4.5M) — too biased to use.

allp = pd.concat(frames, ignore_index=True)
MINS = {"NBA": NBA_MIN, "NFL": NFL_MIN, "MLB": MLB_MIN}
allp["league_min"] = allp.apply(lambda r: MINS[r.league].get(int(r.year)), axis=1)
allp = allp.dropna(subset=["league_min"])

# ---- validate the minimum schedules against the data ----
print("Minimum-salary check (CBA minimum vs. data):")
for lg, g in allp.groupby("league"):
    for y in sorted(g.year.unique())[::max(1, len(g.year.unique()) // 5)] + [g.year.max()]:
        s = g[g.year == y].salary
        mn = MINS[lg][y]
        at = ((s >= mn) & (s <= mn * 1.02)).sum()
        below = (s < mn).sum()
        print(f"  {lg} {y}: min ${mn:>9,.0f} | players paid exactly ~min: {at:>4} "
              f"| below min (partial pay, dropped): {below:>4} | of {len(s)}")

full = allp[allp.salary >= allp.league_min].copy()
full.to_csv(os.path.join(OUT, "salaries_all.csv"), index=False)
print("\nPopulation after the full-season rule:")
print(full.groupby("league").agg(seasons=("year", "nunique"), first=("year", "min"),
                                 last=("year", "max"), player_seasons=("salary", "size"))
          .to_string())
