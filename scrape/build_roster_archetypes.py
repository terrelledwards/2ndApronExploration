"""Roster-construction heuristic: player archetypes + team stages.

PLAYER ARCHETYPES (6, rule-based, anchored to the k-means clusters that emerged
from season-normalized BPM x %-of-cap x experience). Rules are evaluated in order;
first match wins. `overpaid_star` is a flag on Max Anchors with negative surplus.

  Max Anchor        pct_of_cap >= 20  (top-pay tier)            [overpaid if surplus<0]
  Young Bargain     exp <= 5, cap < 15, above-avg (bpm_z >= .2)
  Unproven Prospect exp <= 4, cap < 10, not-yet (bpm_z < .2)
  Veteran Filler    exp >= 9, cap < 20, not a star (bpm_z < .5)
  Fair-Value Starter bpm_z >= .1 and cap in [10,20)
  Negative-Value    everything else (mid pay, below-average, mid-career)

TEAM STAGE (6, from roster geometry). Uses: genuine stars (BPM>=3), net surplus,
share below replacement, minutes-weighted experience ("core age"), and the
best-vs-richest geometry (is the best player also the highest paid?).

  Rebuilding   no star, lots below replacement, young & cheap
  Ascending    a young/cheap leader (best player, not the richest), >=1 star, positive surplus
  Contender    >=1 star, positive net surplus, thin dead weight, star roughly earns pay
  Top-Heavy    an overpaid max anchor + weak/negative support (window blocked)
  Aging        old core, modest surplus, few young pieces
  Retooling    mixed / no clear identity (catch-all)

Cross-checks each rule set against an independent k-means and prints agreement.
Outputs: data/player_archetypes.csv, data/team_stages.csv
"""
import os
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

spine = pd.read_csv(os.path.join(DATA, "player_season_spine.csv"))
tps = pd.read_csv(os.path.join(DATA, "team_player_salaries.csv"))
payrolls = pd.read_csv(os.path.join(DATA, "team_payrolls.csv"))

# ---- per-team-season player rows with impact (each player's cap hit vs a team) ----
imp = spine[["season", "player_id", "player", "bpm", "vorp", "mp",
             "experience", "surplus_value"]]
p = tps.merge(imp, on=["season", "player_id"], how="left", suffixes=("", "_s"))
p = p[(p.mp >= 500) & p.bpm.notna() & p.pct_of_cap.notna() & p.experience.notna()].copy()
p["player"] = p["player"].fillna(p["player_s"])
p["bpm_z"] = p.groupby("season").bpm.transform(lambda x: (x - x.mean()) / x.std(ddof=0))


# ---------- player archetypes ----------
def archetype(r):
    cap, z, exp = r.pct_of_cap, r.bpm_z, r.experience
    if cap >= 20:
        return "Max Anchor"
    if exp <= 5 and cap < 15 and z >= 0.2:
        return "Young Bargain"
    if exp <= 4 and cap < 10:
        return "Unproven Prospect"
    if exp >= 9 and cap < 20 and z < 0.5:
        return "Veteran Filler"
    if z >= 0.1 and 10 <= cap < 20:
        return "Fair-Value Starter"
    return "Negative-Value"


p["archetype"] = p.apply(archetype, axis=1)
p["overpaid_star"] = (p.archetype == "Max Anchor") & (p.surplus_value < 0)

# cross-check vs independent k-means on the same features
feat = StandardScaler().fit_transform(p[["bpm_z", "pct_of_cap", "experience"]])
p["km"] = KMeans(n_clusters=6, n_init=10, random_state=0).fit_predict(feat)
# each k-means cluster's dominant archetype, then agreement rate
dom = p.groupby("km").archetype.agg(lambda s: s.value_counts().index[0])
p["km_arche"] = p.km.map(dom)
agree = (p.archetype == p.km_arche).mean()

p_out = p[["season", "team", "player", "player_id", "bpm", "bpm_z", "vorp",
           "pct_of_cap", "experience", "surplus_value", "archetype", "overpaid_star"]]
p_out.to_csv(os.path.join(DATA, "player_archetypes.csv"), index=False)

print("=== PLAYER ARCHETYPES ===")
print(p.archetype.value_counts().to_string())
print(f"overpaid Max Anchors: {int(p.overpaid_star.sum())} of {int((p.archetype=='Max Anchor').sum())}")
print(f"rule vs k-means dominant-archetype agreement: {agree:.0%}\n")


# ---------- team stages ----------
def era(s):
    y = int(str(s)[:4])
    return ("2005 CBA" if y <= 2010 else "2011 CBA" if y <= 2016
            else "2017 CBA" if y <= 2022 else "2023 CBA (apron)")


ratio_of = {(r.season, r.team): r.payroll_cap_ratio for r in payrolls.itertuples()}
rows = []
for (season, team), g in p.groupby(["season", "team"]):
    g = g.sort_values("mp", ascending=False)
    core = g.head(9)                                   # rotation core by minutes
    best = g.loc[g.bpm.idxmax()]
    rich = g.loc[g.pct_of_cap.idxmax()]
    n_stars = int((g.bpm >= 3).sum())
    net_surplus = float(g.surplus_value.sum())
    below = float((g.bpm < -2).mean())
    core_age = float(np.average(core.experience, weights=core.mp))
    ratio = ratio_of.get((season, team), np.nan)
    overpaid_anchor = bool(((g.archetype == "Max Anchor") & (g.surplus_value < 0)
                            & (g.pct_of_cap >= 25)).any())

    superstar = best.bpm >= 6
    multi_star = n_stars >= 2
    strong = net_surplus > 0 and below <= 0.25
    young_core = core_age <= 5.5
    old_core = core_age >= 8.0
    expensive = (ratio >= 1.25) if pd.notna(ratio) else False
    weak_support = below >= 0.28 or net_surplus <= 0            # genuinely thin or negative

    if n_stars == 0 and (below >= 0.28 or net_surplus <= 2):
        stage = "Rebuilding"                                     # no star, weak
    elif (overpaid_anchor or expensive) and weak_support and not (multi_star and strong):
        stage = "Top-Heavy"                                      # paying up, thin support
    elif (multi_star or superstar) and strong:
        stage = "Contender"                                      # elite now
    elif young_core and n_stars >= 1 and net_surplus > 0:
        stage = "Ascending"                                      # young, a star, value
    elif old_core and not multi_star:
        stage = "Aging"                                          # old core, past peak
    else:
        stage = "Retooling"                                      # middling / no identity

    rows.append({
        "season": season, "era": era(season), "team": team,
        "stage": stage, "n_stars": n_stars, "net_surplus": round(net_surplus, 1),
        "below_repl_share": round(below, 2), "core_age": round(core_age, 1),
        "payroll_cap_ratio": round(ratio, 3) if pd.notna(ratio) else None,
        "best_player": best.player, "best_bpm": round(best.bpm, 1),
        "richest_player": rich.player, "richest_cap": round(rich.pct_of_cap, 1),
        "best_is_richest": bool(best.player_id == rich.player_id),
        "overpaid_anchor": overpaid_anchor,
    })

t = pd.DataFrame(rows)
t = t.merge(payrolls[["season", "team", "spend_tier"]], on=["season", "team"], how="left")
t.to_csv(os.path.join(DATA, "team_stages.csv"), index=False)

# cross-check: team-level k-means on the stage features
tf = t[["n_stars", "net_surplus", "below_repl_share", "core_age"]].fillna(0)
t["km"] = KMeans(n_clusters=6, n_init=10, random_state=0).fit_predict(StandardScaler().fit_transform(tf))
tdom = t.groupby("km").stage.agg(lambda s: s.value_counts().index[0])
t_agree = (t.stage == t.km.map(tdom)).mean()

print("=== TEAM STAGES ===")
print(t.stage.value_counts().to_string())
print(f"rule vs k-means dominant-stage agreement: {t_agree:.0%}")
