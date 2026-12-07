# Grafana dashboard — Local LLM vs Claude Pro

Static Grafana dashboard comparing **local inference cost & speed** (RTX 3080 12 GB +
Ryzen 7 9700X, Qwen4-35B-A3B via Strata) against **Claude Pro** and the Claude API,
across Norway (NO1), UK, and US average power prices.

No Prometheus, no database — the dashboard reads `data.json` straight from this repo
via the [Infinity](https://grafana.com/grafana/plugins/yesoreyeram-infinity-datasource/)
datasource plugin.

![mockup](../assets/cost-compare.png)

## Files

| File | Purpose |
|---|---|
| `dashboard.json` | Importable Grafana dashboard (15 panels) |
| `data.json` | Generated panel data — **do not edit by hand** |
| `prices.json` | **Inputs** — power wattages, electricity prices, Claude pricing |
| `build_data.py` | Regenerates `data.json` from `prices.json` + `../results/results.json` |

## Install

### 1. Grafana

```powershell
winget install GrafanaLabs.Grafana
# or download the Windows installer from https://grafana.com/grafana/download
```

Grafana runs at <http://localhost:3000> (default login `admin` / `admin`).

### 2. Infinity datasource plugin

```powershell
grafana-cli plugins install yesoreyeram-infinity-datasource
# restart Grafana afterwards
```

Then in the UI: **Connections → Data sources → Add → Infinity** (no URL/auth needed —
queries in the dashboard carry their own URLs).

### 3. Import the dashboard

**Dashboards → Import → Upload `dashboard.json`** → when prompted, pick your Infinity
datasource for the `DS_INFINITY` variable → Import.

## How the data flows

```
prices.json (inputs) ─┐
                      ├─> build_data.py ─> data.json ─(git push)─> GitHub raw URL ─> Grafana
results/results.json ─┘
```

The dashboard queries `https://raw.githubusercontent.com/CaptMikeDK/local-llm-strata-opencode/main/grafana/data.json`,
so **any change goes live after you push** — no Grafana restart needed.

### Updating numbers

1. Edit `prices.json` (power prices, wattages, Claude pricing), or re-run
   `scripts/strata_bench.py` to refresh `results/results.json`.
2. `python build_data.py` (from this folder).
3. Commit + push. The dashboard picks it up on next refresh.

## The math (transparent)

- **Power model:** GPU 320 W (3080 TGP) + CPU 88 W (9700X PPT) + 40 W board/RAM/SSD
  = 448 W DC; ÷ 0.88 PSU efficiency → **509 W wall draw**.
  *These are rated values, not measured — swap in smart-plug/HWiNFO numbers in
  `prices.json` whenever you have them.*
- **Energy:** 121.8 tok/s decode → 0.44 MTok/h → **1.16 kWh per 1M output tokens**.
- **Cost/MTok:** kWh/MTok × regional price. Norway NO1 2026 avg 2.11 NOK/kWh →
  ~$0.25; UK ~$0.36; US ~$0.20. Claude Sonnet API: $10/MTok.
- **Monthly:** 0.509 kW × hours/day × 30 days × regional price, vs Claude Pro $20/mo.

## Panels

1. **Stat row** — decode/prefill tok/s, TTFT, wall power, kWh/MTok, tokens/day
2. **Speed — what we're on** — measured bench results table
3. **Power breakdown** — pie: GPU / CPU / board / PSU loss
4. **Cost per 1M output tokens** — Sonnet API vs local in three regions
5. **Monthly cost vs Claude Pro** — grouped bars at 1/4/8 h/day + Pro reference
6. **Break-even & limits** — GPU payback, caps
7. **Cost per 1M tokens — Local vs Claude Sonnet API** — headline bar chart,
   "Local (this rig)" (green) vs "Sonnet API ($10/MTok)" (orange)
8. **GPU head-to-head** — spec table: RTX 3080 12 GB (default, measured) vs
   RTX 3060 8 GB / RTX 3050 8 GB (estimated)
9. **Decode / Prefill — RTX 3080 12 GB vs RTX 3060 8 GB** — side-by-side bar
   charts showing the diff; green = measured 3080, orange = estimated 3060 8 GB
   (midpoints of the COST-COMPARE.md ranges)

## Caveats

- Static snapshot by design (option B): numbers update only when you re-run
  `build_data.py` and push.
- Claude publishes **no token caps** for subscriptions; the $20 Pro line is a price
  reference, not a usage guarantee. The 5-hour reset is the real limit.
- UK/US prices are averages (Ofgem-era / EIA), not spot — Norway uses real Nord Pool
  data (see `../COST-COMPARE.md`).