"""Cap study — data collection (does a salary cap improve balance / mid-wage pay?).

Fetches, into the git-ignored scrape/cache/capstudy/ tree:
  1. Lahman database (CRAN `Lahman` package source; MLB salaries 1985-2016 + standings)
  2. OverTheCap historical contracts via nflverse (per-season NFL cap hits)
  3. Long-run standings: NBA 1985-2026 and NHL 1985-2026 from Sports-Reference; NFL
     1984-2025 from Wikipedia (Pro-Football-Reference returns 403 to automated
     requests), validated against nflverse game results -> data/capstudy/standings_*.csv
     (MLB standings come straight from Lahman's Teams table.)
  4. [opt-in, --mlb2025] MLB 2025 salaries from B-Ref player pages. Not used: B-Ref
     omits pre-arbitration minimum earners, so the sample is badly top-heavy.

Every page is cached; re-runs never re-hit the network. All Sports-Reference
requests share ONE throttle (3.5s) because the rate limit spans their sites.

Run:  .venv/bin/python scrape/capstudy_fetch.py [--skip-mlb2025]
"""
import os
import re
import sys
import time
import tarfile
import requests
import pandas as pd
from io import StringIO

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(HERE, "cache", "capstudy")
OUT = os.path.join(ROOT, "data", "capstudy")
for d in (CACHE, OUT, os.path.join(CACHE, "pages")):
    os.makedirs(d, exist_ok=True)

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}
DELAY = 3.5
_last = [0.0]


def log(*a):
    print(*a, flush=True)


def get(url, key):
    """Throttled + cached GET for Sports-Reference pages."""
    path = os.path.join(CACHE, "pages", key + ".html")
    if os.path.exists(path) and os.path.getsize(path) > 2000:
        return open(path, encoding="utf-8", errors="ignore").read()
    wait = DELAY - (time.monotonic() - _last[0])
    if wait > 0:
        time.sleep(wait)
    for attempt in range(5):
        try:
            r = requests.get(url, headers=UA, timeout=30)
        except requests.RequestException as e:
            log(f"   net error {e}; retry"); time.sleep(10); continue
        _last[0] = time.monotonic()
        if r.status_code == 200:
            open(path, "w", encoding="utf-8").write(r.text)
            return r.text
        if r.status_code == 429:
            log(f"   429 rate-limited; sleeping {90*(attempt+1)}s"); time.sleep(90 * (attempt + 1)); continue
        if r.status_code == 404:
            return None
        log(f"   HTTP {r.status_code} {url}"); time.sleep(10)
    return None


def download(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    r = requests.get(url, headers=UA, timeout=180)
    r.raise_for_status()
    open(dest, "wb").write(r.content)
    return dest


# ---------------------------------------------------------------- bulk sources
def fetch_bulk():
    idx = requests.get("https://cran.r-project.org/web/packages/Lahman/index.html", headers=UA, timeout=30).text
    tgz = re.search(r"Lahman_[0-9.\-]+\.tar\.gz", idx).group(0)
    dest = download(f"https://cran.r-project.org/src/contrib/{tgz}", os.path.join(CACHE, "lahman", tgz))
    xdir = os.path.join(CACHE, "lahman", "x")
    if not os.path.isdir(os.path.join(xdir, "Lahman")):
        with tarfile.open(dest) as tf:
            members = [m for m in tf.getmembers() if m.name.startswith("Lahman/data/")
                       and m.name.endswith(".RData") and ".." not in m.name]
            tf.extractall(xdir, members=members, filter="data")
    log(f"lahman: {tgz}")
    download("https://github.com/nflverse/nflverse-data/releases/download/contracts/historical_contracts.parquet",
             os.path.join(CACHE, "nfl", "historical_contracts.parquet"))
    log("nfl contracts: ok")


# ---------------------------------------------------------------- standings
def rows_with_stats(html, team_re):
    """Yield (team, {data-stat: text}) for every table row with a team link."""
    html = html.replace("<!--", "").replace("-->", "")
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        m = re.search(team_re, row)
        if not m:
            continue
        stats = {k: re.sub(r"<[^>]+>", "", v).strip()
                 for k, v in re.findall(r'data-stat="([a-z_]+)"[^>]*>(.*?)</t[dh]>', row, re.S)}
        yield m.group(1), stats


def num(x):
    try:
        return float(str(x).replace(",", ""))
    except ValueError:
        return None


def standings(league, years, url_fmt, team_fmt):
    rows = []
    for y in years:
        html = get(url_fmt.format(y=y), f"{league}_standings_{y}")
        if not html:
            log(f"   {league} {y}: no page"); continue
        seen = set()
        for team, st in rows_with_stats(html, team_fmt.format(y=y)):
            w, l = num(st.get("wins")), num(st.get("losses"))
            if w is None or l is None or team in seen:
                continue
            seen.add(team)
            t = num(st.get("ties")) or 0.0
            otl = num(st.get("losses_ot")) or 0.0
            gp = num(st.get("games")) or (w + l + t + otl)
            pts = num(st.get("points"))
            rows.append({"league": league, "season": y, "team": team, "gp": gp, "w": w, "l": l,
                         "t": t, "otl": otl, "pts": pts})
        log(f"   {league} {y}: {len(seen)} teams")
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, f"standings_{league}.csv"), index=False)
    log(f"{league} standings: {len(df)} team-seasons")


_wlast = [0.0]


def get_wiki(url, key):
    """Cached GET for Wikipedia (polite 1s throttle; separate from Sports-Reference)."""
    path = os.path.join(CACHE, "pages", key + ".html")
    if os.path.exists(path) and os.path.getsize(path) > 2000:
        return open(path, encoding="utf-8", errors="ignore").read()
    wait = 1.0 - (time.monotonic() - _wlast[0])
    if wait > 0:
        time.sleep(wait)
    r = requests.get(url, headers={"User-Agent": "capstudy-research/1.0 (sports economics analysis)"},
                     timeout=30)
    _wlast[0] = time.monotonic()
    if r.status_code != 200:
        log(f"   wiki HTTP {r.status_code} {url}"); return None
    open(path, "w", encoding="utf-8").write(r.text)
    return r.text


def clean_team(name):
    name = re.sub(r"\[.*?\]", "", str(name))
    name = re.sub(r"^\(\d+\)\s*", "", name.strip())
    name = re.sub(r"^[a-z\*]{1,2}\s*[–-]\s*", "", name)     # clinch markers: x–, y–, z–, e–
    return name.replace("*", "").replace("†", "").strip()


def nfl_standings():
    """NFL standings 1984-2025 from Wikipedia season pages (Pro-Football-Reference blocks
    automated requests), validated against nflverse game results for 1999-2025."""
    rows = []
    for y in range(1984, 2026):
        html = get_wiki(f"https://en.wikipedia.org/wiki/{y}_NFL_season", f"nfl_wiki_{y}")
        if not html:
            continue
        seen = set()
        for t in pd.read_html(StringIO(html)):
            cols = [str(c[-1] if isinstance(c, tuple) else c).strip() for c in t.columns]
            if not ({"W", "L"} <= set(cols) and ("T" in cols or "PCT" in cols)):
                continue
            t.columns = cols
            for r in t.itertuples(index=False):
                team = clean_team(r[0])
                w, l = num(getattr(r, "W", None)), num(getattr(r, "L", None))
                # skip conference-seeding tables (first column is a rank, not a team)
                if not re.search(r"[A-Za-z]", team) or w is None or l is None or team in seen:
                    continue
                d = dict(zip(cols, r))
                seen.add(team)
                rows.append({"league": "nfl", "season": y, "team": team, "w": w, "l": l,
                             "t": num(d.get("T")) or 0.0, "otl": 0.0, "pts": None,
                             "gp": w + l + (num(d.get("T")) or 0.0)})
        log(f"   nfl {y}: {len(seen)} teams")
    df = pd.DataFrame(rows)

    # validation vs nflverse game results (sorted win% vector per season must match)
    gpath = download("https://github.com/nflverse/nfldata/raw/master/data/games.csv",
                     os.path.join(CACHE, "nfl", "games.csv"))
    g = pd.read_csv(gpath)
    g = g[(g.game_type == "REG") & g.home_score.notna()]
    res = []
    for r in g.itertuples():
        hw = 1 if r.home_score > r.away_score else 0
        aw = 1 if r.away_score > r.home_score else 0
        tie = 1 if r.home_score == r.away_score else 0
        res += [(r.season, r.home_team, hw, aw, tie), (r.season, r.away_team, aw, hw, tie)]
    nv = pd.DataFrame(res, columns=["season", "team", "w", "l", "t"]).groupby(["season", "team"]).sum()
    wp = lambda s: ((s.w + 0.5 * s.t) / (s.w + s.l + s.t)).round(4)
    ok = bad = 0
    for y, gy in nv.reset_index().groupby("season"):
        wy = df[df.season == y]
        if wy.empty:
            continue
        same = sorted(wp(wy)) == sorted(wp(gy))
        ok += same; bad += (not same)
        if not same:
            log(f"   validation MISMATCH {y}")
    log(f"   nfl validation vs nflverse: {ok} seasons match, {bad} mismatch")
    df.to_csv(os.path.join(OUT, "standings_nfl.csv"), index=False)
    log(f"nfl standings: {len(df)} team-seasons")


def fetch_standings():
    standings("nba", range(1985, 2027), "https://www.basketball-reference.com/leagues/NBA_{y}.html",
              r'/teams/([A-Z]{{3}})/{y}\.html')
    nfl_standings()
    standings("nhl", [y for y in range(1985, 2027) if y != 2005],
              "https://www.hockey-reference.com/leagues/NHL_{y}.html", r'/teams/([A-Z]{{3}})/{y}\.html')


# ---------------------------------------------------------------- MLB 2025 salaries
def fetch_mlb_salaries(year=2025):
    lg = get(f"https://www.baseball-reference.com/leagues/majors/{year}.shtml", f"mlb_league_{year}")
    teams = sorted(set(re.findall(rf"/teams/([A-Z]{{3}})/{year}\.shtml", lg or "")))
    log(f"MLB {year}: {len(teams)} teams")
    roster = {}
    for t in teams:
        h = get(f"https://www.baseball-reference.com/teams/{t}/{year}.shtml", f"mlb_team_{t}_{year}")
        h = (h or "").replace("<!--", "").replace("-->", "")
        m = re.search(r'<table[^>]*id="appearances".*?</table>', h, re.S)
        for pid in set(re.findall(r'data-append-csv="([^"]+)"', m.group(0) if m else "")):
            roster.setdefault(pid, set()).add(t)
    log(f"MLB {year}: {len(roster)} unique players")
    out = []
    for i, (pid, tms) in enumerate(sorted(roster.items()), 1):
        h = get(f"https://www.baseball-reference.com/players/{pid[0]}/{pid}.shtml", f"mlb_player_{pid}")
        h = (h or "").replace("<!--", "").replace("-->", "")
        m = re.search(r'<table[^>]*id="br-salaries".*?</table>', h, re.S)
        sal = None
        if m:
            try:
                t = pd.read_html(StringIO(m.group(0)))[0]
                r = t[t["Year"].astype(str) == str(year)]
                if len(r):
                    sal = num(re.sub(r"[^0-9]", "", str(r.iloc[0]["Salary"])) or None)
                    team = str(r.iloc[0]["Tm"])
            except (ValueError, KeyError):
                pass
        name = re.search(r"<h1[^>]*>\s*<span>([^<]+)</span>", h)
        out.append({"season": year, "player_id": pid, "player": name.group(1) if name else pid,
                    "teams": "/".join(sorted(tms)), "salary": sal,
                    "salary_team": team if sal else None})
        if i % 100 == 0:
            log(f"   {i}/{len(roster)} players")
            pd.DataFrame(out).to_csv(os.path.join(OUT, f"mlb_salaries_{year}.csv"), index=False)
    df = pd.DataFrame(out)
    df.to_csv(os.path.join(OUT, f"mlb_salaries_{year}.csv"), index=False)
    log(f"MLB {year}: {df.salary.notna().sum()} of {len(df)} players with a salary")


if __name__ == "__main__":
    fetch_bulk()
    fetch_standings()
    # Opt-in only: B-Ref lists 2025 salaries for just 543 of 1,470 players (median $4.5M,
    # only 11 near the $760k minimum) because it omits pre-arbitration minimum earners.
    # Too biased for distribution work, so MLB distributions use Lahman 1985-2016.
    if "--mlb2025" in sys.argv:
        fetch_mlb_salaries(2025)
    log("DONE")
