#!/usr/bin/env python3
"""Build grafana/data.json from prices.json (inputs) + results/results.json (bench).

Usage:  python build_data.py            (from the grafana/ folder, or repo root)
Re-run after editing prices.json or after a fresh strata_bench.py run, then
commit + push — the Grafana dashboard reads data.json from GitHub raw URLs.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

prices = json.loads((HERE / "prices.json").read_text(encoding="utf-8"))
results = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))

# ---------------------------------------------------------------- power model
p = prices["power"]
dc_w = p["gpu_w"] + p["cpu_w"] + p["other_w"]
wall_w = round(dc_w / p["psu_eff"])
psu_loss_w = wall_w - dc_w

# ------------------------------------------------------------- energy model
decode_phases = results["phases"]["decode"]
decode_tps = round(sum(d["engine_decode_tps"] for d in decode_phases) / len(decode_phases), 1)
prefill_tps = round(max(d["engine_prefill_tps"] for d in results["phases"]["prefill"]), 0)
ttft_short = round(results["phases"]["prefill"][0]["ttft_s"], 2)
spec_accept = round(sum(d["draft_accepted"] for d in decode_phases) / sum(d["draft_n"] for d in decode_phases), 2)

mtok_per_hour = decode_tps * 3600 / 1e6
kwh_per_mtok = round(wall_w / 1000 / mtok_per_hour, 2)
tokens_per_day_m = round(decode_tps * 86400 / 1e6, 1)

# ------------------------------------------------------------- cost per MTok
pr = prices["prices"]
norway_usd_kwh = pr["norway_nok_kwh"] / pr["usd_nok"]
uk_usd_kwh = pr["uk_gbp_kwh"] / pr["usd_gbp"]
us_usd_kwh = pr["us_usd_kwh"]

regions = {
    "Norway": norway_usd_kwh,
    "UK": uk_usd_kwh,
    "US": us_usd_kwh,
}

cost_per_mtok = {name: round(rate * kwh_per_mtok, 2) for name, rate in regions.items()}

# ------------------------------------------------------- monthly cost by usage
kw = wall_w / 1000
monthly = {}
for hours in (1, 4, 8):
    kwh_month = kw * hours * 30
    monthly[f"{hours} h/day"] = {name: round(rate * kwh_month, 1) for name, rate in regions.items()}

pro = prices["claude"]["pro_usd_month"]
cmax = prices["claude"]["max_usd_month"]
cultra = prices["claude"]["ultra_usd_month"]


# Break-even: daily GPU hours where local electricity == a flat subscription.
# A day only has 24 h, so anything above that is "never" (unreachable).
def _be_hours(plan_usd, rate_usd_kwh):
    return plan_usd / (30 * kw * rate_usd_kwh)


def _be_label(plan_usd):
    # Daily GPU hours where local electricity equals the subscription, per
    # region. A day has 24 h, so a break-even above 24 h/day is unreachable.
    hrs = {name: _be_hours(plan_usd, rate) for name, rate in regions.items()}
    reachable = {n: h for n, h in hrs.items() if h <= 24}
    if not reachable:
        # Even the cheapest-power region can't reach it within a day.
        return f"never — needs {min(hrs.values()):.0f}+ h/day"
    if len(reachable) == len(hrs):
        lo = min(reachable.values())
        hi = max(reachable.values())
        lo_n = min(reachable, key=reachable.get)
        hi_n = max(reachable, key=reachable.get)
        return f"~{lo:.0f}–{hi:.0f} h/day ({lo_n}–{hi_n})"
    # Mixed: only the dearest-power region(s) can reach it in 24 h.
    easy_n = min(reachable, key=reachable.get)
    never = "/".join(n for n in hrs if n not in reachable)
    return f"~{reachable[easy_n]:.0f} h/day ({easy_n}); never in {never}"


# Quick lookup for the 3080-vs-3060 8 GB diff panels below.
_gc = {g["card"]: g for g in prices["gpu_compare"]["gpus"]}

# ------------------------------------------------------- hybrid workflow model
# Claude-subscription-first, local-LLM-overflow: the subscription covers an
# estimated monthly token allowance; overflow beyond it runs on the local rig
# (Norway power) instead of buying API credits. Allowances are COMMUNITY
# ESTIMATES — Anthropic publishes no token caps (see prices.json "hybrid").
# The headline (local overflow ~40x cheaper than API credits) is allowance-
# independent: it only uses the Sonnet API rate and the computed local $/MTok.
hy = prices["hybrid"]
allowance_mtok = hy["max_allowance_mtok_month"]
overflow_api_mtok = hy["overflow_usd_mtok"]
local_mtok_norway = cost_per_mtok["Norway"]
hybrid_rows = []
for usage_mtok in hy["usage_scenarios_mtok_month"]:
    overflow = max(0.0, usage_mtok - allowance_mtok)
    hybrid_rows.append(
        {
            "usage": f"{usage_mtok}M",
            "hybrid_cost": round(cmax + overflow * local_mtok_norway, 2),
            "api_cost": round(cmax + overflow * overflow_api_mtok, 2),
            "local_cost": round(usage_mtok * local_mtok_norway, 2),
        }
    )

# ------------------------------------------------------------------- assemble
data = {
    "meta": {
        **prices["meta"],
        "decode_tps": decode_tps,
        "prefill_tps": prefill_tps,
        "ttft_short_s": ttft_short,
        "spec_accept_rate": spec_accept,
        "wall_w": wall_w,
        "kwh_per_mtok": kwh_per_mtok,
        "tokens_per_day_m": tokens_per_day_m,
        "claude_pro_usd": pro,
        "claude_max_usd": cmax,
        "claude_ultra_usd": cultra,
        "sonnet_api_usd_mtok": prices["claude"]["sonnet_api_usd_mtok"],
    },
    "stats": [
        {"label": "Decode", "value": decode_tps, "unit": "tok/s", "color": "green"},
        {"label": "Prefill", "value": prefill_tps, "unit": "tok/s", "color": "blue"},
        {"label": "TTFT (short)", "value": ttft_short, "unit": "s", "color": "blue"},
        {"label": "Wall power", "value": wall_w, "unit": "W", "color": "orange"},
        {"label": "kWh / 1M tokens", "value": kwh_per_mtok, "unit": "", "color": "orange"},
        {"label": "Tokens / day (24h)", "value": int(tokens_per_day_m * 1e6), "unit": "", "color": "green"},
    ],
    "speed": [
        {"metric": "Decode", "value": decode_tps, "unit": "tok/s"},
        {"metric": "Prefill", "value": prefill_tps, "unit": "tok/s"},
        {"metric": "Spec-accept", "value": round(spec_accept * 100), "unit": "%"},
        {"metric": "Context", "value": results["health"]["max_context"] // 1000, "unit": "K"},
    ],
    "power": [
        {"component": "GPU RTX 3080", "watts": p["gpu_w"]},
        {"component": "CPU Ryzen 7 9700X", "watts": p["cpu_w"]},
        {"component": "Board / RAM / SSD / fans", "watts": p["other_w"]},
        {"component": "PSU loss (~12%)", "watts": psu_loss_w},
    ],
    "cost_per_mtok": [
        {"option": "Sonnet API", "usd": prices["claude"]["sonnet_api_usd_mtok"]},
        {"option": "UK local", "usd": cost_per_mtok["UK"]},
        {"option": "Norway NO1", "usd": cost_per_mtok["Norway"]},
        {"option": "US avg", "usd": cost_per_mtok["US"]},
    ],
    "monthly": [
        {
            "usage": usage,
            "Norway": vals["Norway"],
            "UK": vals["UK"],
            "US": vals["US"],
            "ClaudePro": pro,
            "ClaudeMax": cmax,
            "ClaudeUltra": cultra,
        }
        for usage, vals in monthly.items()
    ],
    "breakeven": [
        {"item": "GPU payback vs Claude Pro", "value": "~30 months"},
        {"item": "vs Sonnet API (heavy use)", "value": "~2 weeks"},
        {"item": "Local power = Claude Pro at", "value": _be_label(pro)},
        {"item": "Local power = Claude Max at", "value": _be_label(cmax)},
        {"item": "Local power = Claude Ultra at", "value": _be_label(cultra)},
        {"item": "Caps", "value": "None — only limit: 131K context"},
    ],
    # Hybrid workflow: Claude subscription tokens first, local LLM for overflow.
    # Monthly cost by output-token usage. Allowance = community estimate (see above).
    "hybrid": hybrid_rows,
    "gpu_compare": [
        {
            "card": g["card"],
            "decode_tps": g["decode_tps"],
            "prefill_tps": g["prefill_tps"],
            "tgp_w": g["tgp_w"],
            "bandwidth_gbs": g["bandwidth_gbs"],
            "status": g["status"],
            "fits_35b": "yes" if g["fits_35b"] else "no",
        }
        for g in prices["gpu_compare"]["gpus"]
    ],
    # 3080-vs-3060 8 GB head-to-head diff (wide format: one row per metric,
    # one numeric column per card -> two-entry legend, green vs orange).
    # 3060 8 GB figures are midpoints of the estimated ranges in COST-COMPARE.md.
    "gpu_diff_decode": [
        {
            "metric": "Decode (tok/s)",
            "RTX 3080 12 GB": _gc["RTX 3080 12 GB"]["decode_tps"],
            "RTX 3060 8 GB": _gc["RTX 3060 8 GB"]["decode_tps"],
        }
    ],
    "gpu_diff_prefill": [
        {
            "metric": "Prefill (tok/s)",
            "RTX 3080 12 GB": _gc["RTX 3080 12 GB"]["prefill_tps"],
            "RTX 3060 8 GB": _gc["RTX 3060 8 GB"]["prefill_tps"],
        }
    ],
    # Two-series local-vs-API comparison for the "Cost per 1M tokens" panel.
    # Wide format (one row, two numeric columns) so the Grafana bar chart shows
    # a two-entry legend: "Local (this rig)" (green) vs "Sonnet API" (orange).
    # "Local (this rig)" uses the Norway NO1 rate (the repo's home region).
    "cost_compare": [
        {
            "category": "Cost / 1M output tokens",
            "Local (this rig)": cost_per_mtok["Norway"],
            "Sonnet API ($10/MTok)": prices["claude"]["sonnet_api_usd_mtok"],
        }
    ],
}

out = HERE / "data.json"
out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print(f"wrote {out}")
print(f"  wall draw: {wall_w} W  ({dc_w} W DC / {p['psu_eff']:.0%} PSU)")
print(f"  decode: {decode_tps} tok/s  prefill: {prefill_tps} tok/s  spec-accept: {spec_accept:.0%}")
print(f"  {kwh_per_mtok} kWh/MTok -> " + ", ".join(f"{k} ${v}" for k, v in cost_per_mtok.items()))
