"""Consolidate all workstream metrics into one compact JSON for the dashboard.

Output: data/dashboard_data.json
"""
import os
import json
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def era(s):
    y = int(str(s)[:4])
    if y <= 2010: return "2005 CBA"
    if y <= 2016: return "2011 CBA"
    if y <= 2022: return "2017 CBA"
    return "2023 CBA (apron)"


def nn(v):
    """JSON-safe: NaN/NA -> None, numpy -> python."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if hasattr(v, "item"):
        return v.item()
    return v


out = {}

# ---- PARITY ---- (parity_analysis.py writes to repo root)
par = pd.read_csv(os.path.join(ROOT, "parity_metrics_by_season.csv"))
out["parity"] = [{
    "season": r.season, "era": era(r.season),
    "eff_contenders": round(r.eff_contenders, 2),
    "top1_share": round(r.top1_share, 3),
    "top3_share": round(r.top3_share, 3),
    "champ": r.champ_team, "champ_rank": int(r.champ_preseason_rank),
    "win_total_std": round(r.win_total_std, 2),
} for r in par.itertuples()]

# ---- TRADES ----
tr = pd.read_csv(os.path.join(DATA, "trade_metrics_by_season.csv"))
out["trades"] = [{
    "season": r.season, "era": r.era,
    "total": int(r.total_trades), "offseason": int(r.offseason),
    "in_season": int(r.in_season), "deadline_week": int(r.deadline_week),
    "multiteam": int(r.multiteam_trades),
    "agg_share": round(r.aggregation_share, 3),
} for r in tr.itertuples()]

# ---- FREE AGENCY ----
fa = pd.read_csv(os.path.join(DATA, "fa_metrics_by_season.csv"))
out["fa"] = [{
    "season": r.season, "era": r.era,
    "median_day_big": nn(r.median_day_big),
    "median_day_rest": nn(r.median_day_rest),
    "star_move_rate": nn(r.star_move_rate),
    "n_big": int(r.n_big_contracts),
} for r in fa.itertuples()]

# ---- COMPENSATION ----
spine = pd.read_csv(os.path.join(DATA, "player_season_spine.csv"))

# (a) star pay as % of cap over time: top-1 and mean of top-5 salaries each season
comp_rows = []
for s, g in spine.dropna(subset=["pct_of_cap"]).groupby("season"):
    top = g.nlargest(5, "total_salary")
    comp_rows.append({
        "season": s, "era": era(s),
        "top1_pct": round(top.pct_of_cap.iloc[0], 2),
        "top5_mean_pct": round(top.pct_of_cap.mean(), 2),
        "top1_player": top.player.iloc[0],
    })
out["star_pay"] = comp_rows

# (b) surplus-value scatter, per season, qualified players only (MP>=500 -> impact_tier set)
q = spine[spine.impact_tier.notna() & spine.pct_of_cap.notna()].copy()
scatter = {}
for s, g in q.groupby("season"):
    scatter[s] = [{
        "p": r.player,
        "cap": round(r.pct_of_cap, 1),
        "bpm": round(r.bpm, 1) if pd.notna(r.bpm) else None,
        "sv": int(r.surplus_value) if pd.notna(r.surplus_value) else None,
        "exp": int(r.experience) if pd.notna(r.experience) else None,
    } for r in g.itertuples()]
out["scatter"] = scatter

# (b2) per-TEAM scatter: each player's cap hit against a specific team's books that
# season (from team_player_salaries), joined to that player's season impact. Surplus is
# recomputed against the team-specific pay tier. Lets the dashboard filter by roster.
tps = pd.read_csv(os.path.join(DATA, "team_player_salaries.csv"))
imp = spine[["season", "player_id", "bpm", "mp"]]
tp = tps.merge(imp, on=["season", "player_id"], how="left")
tp = tp[tp.salary.notna() & tp.bpm.notna() & (tp.mp >= 500)].copy()


def pay_tier(pct):
    if pct < 5:  return 1
    if pct < 15: return 2
    if pct < 25: return 3
    if pct < 30: return 4
    return 5


def impact_tier(bpm):
    if bpm >= 5:  return 5
    if bpm >= 2:  return 4
    if bpm >= 0:  return 3
    if bpm >= -2: return 2
    return 1


# archetype code lookup (season, team, player_id) -> (code, overpaid)
ARCH = {"Max Anchor": "anchor", "Young Bargain": "young", "Unproven Prospect": "prospect",
        "Veteran Filler": "vet", "Fair-Value Starter": "fair", "Negative-Value": "neg"}
pa = pd.read_csv(os.path.join(DATA, "player_archetypes.csv"))
arch_of = {(r.season, r.team, r.player_id): (ARCH.get(r.archetype, "neg"), bool(r.overpaid_star))
           for r in pa.itertuples()}

scatter_team = {}
for (s, team), g in tp.groupby(["season", "team"]):
    pts = []
    for r in g.itertuples():
        pt, it = pay_tier(r.pct_of_cap), impact_tier(r.bpm)
        a, op = arch_of.get((s, team, r.player_id), ("neg", False))
        pts.append({"p": r.player, "cap": round(r.pct_of_cap, 1),
                    "bpm": round(r.bpm, 1), "sv": it - pt, "a": a, "op": op})
    scatter_team.setdefault(s, {})[team] = pts
out["scatter_team"] = scatter_team

# ---- ROSTER STAGES ----
ts = pd.read_csv(os.path.join(DATA, "team_stages.csv"))
stages = {}
for r in ts.itertuples():
    stages.setdefault(r.season, {})[r.team] = {
        "stage": r.stage, "stars": int(r.n_stars), "surplus": round(r.net_surplus, 1),
        "below": round(r.below_repl_share, 2), "age": round(r.core_age, 1),
        "best": r.best_player, "best_bpm": round(r.best_bpm, 1),
        "rich": r.richest_player, "rich_cap": round(r.richest_cap, 1),
        "ratio": nn(r.payroll_cap_ratio),
    }
out["stages"] = stages

# stage -> mean actual wins (validation)
NAMES = {"ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BRK": "Brooklyn Nets",
    "NJN": "New Jersey Nets", "CHA": "Charlotte Bobcats", "CHO": "Charlotte Hornets",
    "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers", "DAL": "Dallas Mavericks",
    "DEN": "Denver Nuggets", "DET": "Detroit Pistons", "GSW": "Golden State Warriors",
    "HOU": "Houston Rockets", "IND": "Indiana Pacers", "LAC": "Los Angeles Clippers",
    "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies", "MIA": "Miami Heat",
    "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves", "NOH": "New Orleans Hornets",
    "NOK": "New Orleans/Oklahoma City Hornets", "NOP": "New Orleans Pelicans",
    "NYK": "New York Knicks", "OKC": "Oklahoma City Thunder", "ORL": "Orlando Magic",
    "PHI": "Philadelphia 76ers", "PHO": "Phoenix Suns", "POR": "Portland Trail Blazers",
    "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs", "SEA": "Seattle SuperSonics",
    "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards"}
wt = pd.read_csv(os.path.join(ROOT, "win_totals.csv"))
tsw = ts.copy()
tsw["team_name"] = tsw.team.map(NAMES)
tsw = tsw.merge(wt[["season", "team", "actual_wins"]], left_on=["season", "team_name"],
                right_on=["season", "team"], how="inner")
sw = tsw.groupby("stage").actual_wins.agg(["mean", "count"]).round(1)
order = ["Contender", "Aging", "Top-Heavy", "Retooling", "Ascending", "Rebuilding"]
out["stage_wins"] = [{"stage": s, "wins": float(sw.loc[s, "mean"]), "n": int(sw.loc[s, "count"])}
                     for s in order if s in sw.index]

# (c) middle-class squeeze: count of 5-15%-of-cap contracts (impact_tier>=3) per season
mc = []
for s, g in spine.dropna(subset=["pct_of_cap"]).groupby("season"):
    mc.append({
        "season": s, "era": era(s),
        "middle_class": int(((g.pct_of_cap >= 5) & (g.pct_of_cap < 15)).sum()),
        "max_plus": int((g.pct_of_cap >= 25).sum()),
        "minimum": int((g.pct_of_cap < 5).sum()),
    })
out["classes"] = mc

# ---- COUNTERFACTUAL TRADES ----
cf = pd.read_csv(os.path.join(DATA, "counterfactual_trades.csv"))
out["counterfactual"] = [{
    "year": int(r.year), "trade": r.trade, "star": r.star, "acq": r.acquirer,
    "tier": r.acq_spend_tier, "agg": int(r.salaries_aggregated), "picks": int(r.picks_out),
    "restricted": bool(r.relies_on_restricted_mechanism),
    "verdict": r.verdict, "reason": r.reason,
} for r in cf.itertuples()]

# ---- BIG-SPENDER AGGREGATION (per season) ----
bs = pd.read_csv(os.path.join(DATA, "bigspender_agg_by_season.csv"))
out["apron_agg"] = [{
    "season": r.season, "era": era(r.season),
    "big": round(r.agg_rate, 3), "all": round(r.agg_rate_all, 3),
} for r in bs.itertuples()]

# ---- CROSS-LEAGUE (Workstream 4) ----
with open(os.path.join(DATA, "cross_league.json")) as f:
    out["cross"] = json.load(f)

# ---- CAP STUDY (does a salary cap help? — MLB lockout question) ----
with open(os.path.join(DATA, "capstudy", "capstudy_summary.json")) as f:
    out["capstudy"] = json.load(f)

# era metadata for shading
out["eras"] = [
    {"name": "2005 CBA", "start": "2005-06", "end": "2010-11"},
    {"name": "2011 CBA", "start": "2011-12", "end": "2016-17"},
    {"name": "2017 CBA", "start": "2017-18", "end": "2022-23"},
    {"name": "2023 CBA (apron)", "start": "2023-24", "end": "2025-26"},
]

path = os.path.join(DATA, "dashboard_data.json")
with open(path, "w") as f:
    json.dump(out, f, separators=(",", ":"))
print(f"wrote {path} ({os.path.getsize(path)//1024} KB)")
print("keys:", list(out.keys()))
print("scatter seasons:", len(out["scatter"]),
      "| total scatter points:", sum(len(v) for v in out["scatter"].values()))
