"""Cap study — NBA salaries 1990-91 through 2004-05 (pre-dates the main salary spine).

Purpose: test whether the NBA's first max salary (1999 CBA) shifted money from stars to
complementary players, and whether that has held through the 2005, 2011, 2017 (supermax)
and 2023 (aprons) agreements. The main spine starts in 2005-06, so this fills 1991-2005.

Reuses scrape_salaries.py's parsing and page cache (same throttle, same B-Ref salaries2
table). Written to its own file so the dashboard's 2005-06+ spine is untouched.

Output: data/capstudy/nba_salaries_1991_2005.csv  (season, season_end, team, player, player_id, salary)
Run:    .venv/bin/python scrape/capstudy_nba_history.py
"""
import os
import sys
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from scrape_salaries import teams_for_season, salaries_for_team_season  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "data", "capstudy", "nba_salaries_1991_2005.csv")
frames = []
for year in range(1991, 2006):                      # season-ending years 1991..2005
    teams = teams_for_season(year)
    n0 = sum(len(f) for f in frames)
    for t in teams:
        df = salaries_for_team_season(t, year)
        if df is not None and not df.empty:
            frames.append(df)
    print(f"{year-1}-{str(year)[2:]}: {len(teams)} teams, {sum(len(f) for f in frames) - n0} salary rows",
          flush=True)
    pd.concat(frames, ignore_index=True).to_csv(OUT, index=False)
print("DONE", flush=True)
