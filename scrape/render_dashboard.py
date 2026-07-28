"""Render the dashboard: inject data/dashboard_data.json into the template.

Reads dashboard_template.html (which contains the `__DATA__` placeholder) and
data/dashboard_data.json, then writes the self-contained nba_apron_dashboard.html.

Run after build_dashboard_data.py:
    .venv/bin/python scrape/render_dashboard.py
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tpl = open(os.path.join(ROOT, "dashboard_template.html"), encoding="utf-8").read()
data = open(os.path.join(ROOT, "data", "dashboard_data.json"), encoding="utf-8").read()

if "__DATA__" not in tpl:
    raise SystemExit("template has no __DATA__ placeholder")

out = tpl.replace("__DATA__", data)
dest = os.path.join(ROOT, "nba_apron_dashboard.html")
open(dest, "w", encoding="utf-8").write(out)
print(f"wrote {dest} ({len(out)//1024} KB)")
