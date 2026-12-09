"""Render the extra result charts (latency anatomy, VRAM budget, disk bench, GPU tiers).

Reads results/results.json for the benchmark-derived charts; disk and GPU-tier
figures use the measured/estimated constants documented in RESULTS.md and
COST-COMPARE.md. Dark theme matches scripts/chart.py.
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
RESULTS = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))

BG = "#0d1117"
PANEL = "#161b22"
TEXT = "#e6edf3"
MUTED = "#8b949e"
GREEN = "#76b900"
ORANGE = "#f78166"
BLUE = "#58a6ff"
PURPLE = "#bc8cff"

plt.rcParams.update(
    {
        "figure.facecolor": BG,
        "axes.facecolor": PANEL,
        "text.color": TEXT,
        "axes.labelcolor": TEXT,
        "xtick.color": MUTED,
        "ytick.color": TEXT,
        "axes.edgecolor": "#30363d",
        "grid.color": "#30363d",
        "font.size": 10,
    }
)


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#30363d", linewidth=0.6, alpha=0.5)
    ax.set_axisbelow(True)


# ---------------------------------------------------------------- latency anatomy
def latency_anatomy():
    ph = RESULTS["phases"]
    rows = [
        ("decode-1\n256 tok out", ph["decode"][0]),
        ("prefill-4K\n3.4K tok prompt", ph["prefill"][2]),
        ("prefill-8K\n6.9K tok prompt", ph["prefill"][3]),
        ("conc-4\n4 parallel reqs", ph["concurrency"]["requests"][3]),
    ]
    fig, ax = plt.subplots(figsize=(10, 5))
    fig.suptitle("Where request time goes — TTFT vs. generation", color=TEXT, fontsize=15, fontweight="bold", y=0.97)
    y = np.arange(len(rows))[::-1]
    ttft = [r[1]["ttft_s"] for r in rows]
    gen = [r[1]["total_s"] - r[1]["ttft_s"] for r in rows]
    ax.barh(y, ttft, color=ORANGE, height=0.55, label="time-to-first-token (prefill + queue)")
    ax.barh(y, gen, left=ttft, color=GREEN, height=0.55, label="token generation (decode)")
    for yi, t, g, r in zip(y, ttft, gen, rows):
        ax.text(t + g + 0.08, yi, f"{t + g:.2f} s total", va="center", color=TEXT, fontsize=10, fontweight="bold")
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows], fontsize=9.5)
    ax.set_xlabel("seconds")
    ax.set_xlim(0, max(t + g for t, g in zip(ttft, gen)) * 1.22)
    # legend below the axes so it never covers bars or annotations
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.13),
        ncol=2,
        fontsize=9,
        facecolor=PANEL,
        edgecolor="#30363d",
        labelcolor=TEXT,
    )
    style(ax)
    ax.grid(axis="x", color="#30363d", linewidth=0.6, alpha=0.5)
    ax.grid(axis="y", visible=False)
    fig.text(
        0.06,
        0.015,
        "Short prompts: TTFT dominates. Long prompts: prefill grows, generation stays ~120 tok/s.\n"
        "Under 4-way parallel load the queue adds seconds to TTFT but per-request speed holds.",
        fontsize=8.5,
        color=MUTED,
        linespacing=1.6,
    )
    fig.tight_layout(rect=[0, 0.11, 1, 0.93])
    out = ASSETS / "latency-anatomy.png"
    fig.savefig(out, dpi=130, facecolor=BG)
    plt.close(fig)
    print("saved:", out)


# ------------------------------------------------------------------ vram budget
def vram_budget():
    used_mib = RESULTS["gpu_after_load"]["vram_used_mib"]
    total_mib = RESULTS["gpu_after_load"]["vram_total_mib"]
    reserve_mib = 1280  # --vram-reserve-mib from the launch config
    used, reserve, total = used_mib / 1024, reserve_mib / 1024, total_mib / 1024
    head = total - used - reserve

    fig = plt.figure(figsize=(11, 3.6))
    fig.suptitle(
        "VRAM budget — RTX 3080 12 GB, Qwen4-35B-A3B UD-Q4_K_XL", color=TEXT, fontsize=14, fontweight="bold", y=0.94
    )
    ax = fig.add_axes([0.06, 0.42, 0.88, 0.38])
    ax.barh(
        [0],
        [used],
        color=GREEN,
        height=0.5,
        label=f"resident model {used:.1f} GB (weights + int8 KV + vision + active experts)",
    )
    ax.barh(
        [0],
        [reserve],
        left=[used],
        color=BLUE,
        height=0.5,
        label=f"Strata reserve {reserve:.2f} GB (--vram-reserve-mib)",
    )
    ax.barh([0], [head], left=[used + reserve], color="#30363d", height=0.5, label=f"headroom {head:.1f} GB")
    ax.text(used / 2, 0, f"{used:.1f} GB", ha="center", va="center", color="#0d1117", fontsize=12, fontweight="bold")
    ax.text(
        used + reserve / 2,
        0,
        f"{reserve:.1f}",
        ha="center",
        va="center",
        color="#0d1117",
        fontsize=9,
        fontweight="bold",
    )
    ax.text(used + reserve + head / 2, 0, f"{head:.1f}", ha="center", va="center", color=TEXT, fontsize=10)
    ax.set_xlim(0, total)
    ax.set_ylim(-0.6, 0.6)
    ax.set_yticks([])
    ax.set_xlabel("GB")
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    # legend as a single row under the bar, outside the axes
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.115),
        ncol=3,
        fontsize=8.5,
        facecolor=PANEL,
        edgecolor="#30363d",
        labelcolor=TEXT,
        handlelength=1.4,
        columnspacing=1.6,
    )
    fig.text(
        0.06,
        0.015,
        "Expert cache window 1.9 / 3.8 GB (Strata monitor, live session): cold MoE experts stay in system RAM\n"
        "and stream in on demand — that is how a 34 GiB pack runs on 12 GB of VRAM.",
        fontsize=8.5,
        color=MUTED,
        linespacing=1.6,
    )
    out = ASSETS / "vram-budget.png"
    fig.savefig(out, dpi=130, facecolor=BG)
    plt.close(fig)
    print("saved:", out)


# ------------------------------------------------------------------- disk bench
def disk_bench():
    drives = ["C:\nKingston 1 TB (OS)", "F:\nKingston 2 TB (models)"]
    seq_r = [5928.9, 5795.1]
    seq_w = [2620.4, 1950.4]
    rand_iops = [18063, 15590]
    rand_mib = [70.6, 60.9]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), gridspec_kw={"width_ratios": [1.3, 1]})
    fig.suptitle(
        "NVMe disk benchmark — unbuffered Win32 I/O, 1 GiB test files",
        color=TEXT,
        fontsize=14,
        fontweight="bold",
        y=0.97,
    )

    x = np.arange(2)
    w = 0.32
    b1 = ax1.bar(x - w / 2, seq_r, w, color=GREEN, label="seq read")
    b2 = ax1.bar(x + w / 2, seq_w, w, color=BLUE, label="seq write")
    for bars in (b1, b2):
        for b in bars:
            ax1.text(
                b.get_x() + b.get_width() / 2,
                b.get_height() + 90,
                f"{b.get_height():,.0f}",
                ha="center",
                fontsize=9.5,
                color=TEXT,
                fontweight="bold",
            )
    ax1.set_xticks(x)
    ax1.set_xticklabels(drives, fontsize=9)
    ax1.set_ylabel("MiB/s")
    ax1.set_ylim(0, 6900)
    ax1.set_title("Sequential throughput", color=TEXT, fontsize=11.5, pad=8)
    ax1.legend(fontsize=9, facecolor=PANEL, edgecolor="#30363d", labelcolor=TEXT)
    style(ax1)

    b3 = ax2.bar(x, rand_iops, 0.45, color=ORANGE)
    for b, m in zip(b3, rand_mib):
        ax2.text(
            b.get_x() + b.get_width() / 2,
            b.get_height() + 260,
            f"{b.get_height():,}\nIOPS  ({m} MiB/s)",
            ha="center",
            fontsize=9,
            color=TEXT,
            fontweight="bold",
        )
    ax2.set_xticks(x)
    ax2.set_xticklabels(["C:", "F:"], fontsize=10)
    ax2.set_ylabel("4K random read IOPS")
    ax2.set_ylim(0, 22500)
    ax2.set_title("4K random read (4K = 4096-byte blocks)", color=TEXT, fontsize=11.5, pad=8)
    style(ax2)

    fig.text(
        0.5,
        0.015,
        "Bypasses the OS page cache (FILE_FLAG_NO_BUFFERING / WRITE_THROUGH) — numbers reflect the NVMe media, not RAM.\n"
        "At ~6 GB/s the ~10 GB resident model slice loads in ~2 s.",
        ha="center",
        fontsize=8.5,
        color=MUTED,
        linespacing=1.6,
    )
    fig.tight_layout(rect=[0, 0.08, 1, 0.92])
    out = ASSETS / "disk-bench.png"
    fig.savefig(out, dpi=130, facecolor=BG)
    plt.close(fig)
    print("saved:", out)


# -------------------------------------------------------------------- GPU tiers
def gpu_tiers():
    labels = ["RTX 3080 12 GB\n(measured)", "RTX 3060 12 GB\n(estimated)", "RTX 3060 8 GB\n(estimated)"]
    decode = [121.8, 55, 30]
    decode_err = [0, 5, 10]
    prefill = [3606, 1450, 1000]
    prefill_err = [0, 100, 200]
    power = [320, 170, 170]

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(13.5, 4.8))
    fig.suptitle(
        "GPU tiers for Qwen4-35B-A3B Q4 — measured vs. extrapolated",
        color=TEXT,
        fontsize=14.5,
        fontweight="bold",
        y=0.97,
    )

    x = np.arange(3)

    ax1.bar([0], [decode[0]], 0.55, color=GREEN)
    ax1.bar([1, 2], decode[1:], 0.55, color=ORANGE, hatch="///", edgecolor=BG)
    ax1.errorbar(x, decode, yerr=decode_err, color=TEXT, capsize=4, linewidth=1.2)
    for xi, v in zip(x, decode):
        ax1.text(xi, v + 6, f"{v:g}", ha="center", fontsize=10, fontweight="bold", color=TEXT)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.5)
    ax1.set_ylabel("decode tok/s")
    ax1.set_ylim(0, 145)
    ax1.set_title("Generation speed", color=TEXT, fontsize=11.5, pad=8)
    style(ax1)

    ax2.bar([0], [prefill[0]], 0.55, color=GREEN)
    ax2.bar([1, 2], prefill[1:], 0.55, color=ORANGE, hatch="///", edgecolor=BG)
    ax2.errorbar(x, prefill, yerr=prefill_err, color=TEXT, capsize=4, linewidth=1.2)
    for xi, v in zip(x, prefill):
        ax2.text(xi, v + 130, f"{v:,}", ha="center", fontsize=10, fontweight="bold", color=TEXT)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=8.5)
    ax2.set_ylabel("prefill tok/s")
    ax2.set_ylim(0, 4300)
    ax2.set_title("Prompt processing", color=TEXT, fontsize=11.5, pad=8)
    style(ax2)

    ax3.bar([0], [power[0]], 0.55, color=GREEN)
    ax3.bar([1, 2], power[1:], 0.55, color=ORANGE, hatch="///", edgecolor=BG)
    for xi, v in zip(x, power):
        ax3.text(xi, v + 10, f"{v} W", ha="center", fontsize=10, fontweight="bold", color=TEXT)
    ax3.set_xticks(x)
    ax3.set_xticklabels(labels, fontsize=8.5)
    ax3.set_ylabel("TGP (board power)")
    ax3.set_ylim(0, 390)
    ax3.set_title("Power draw (board)", color=TEXT, fontsize=11.5, pad=8)
    style(ax3)

    fig.text(
        0.5,
        0.015,
        "3060 figures extrapolated from spec ratios (bandwidth 360/240 vs 760 GB/s; 3,584 vs 8,704 cores) — planning estimates, not measurements.\n"
        "8 GB card: Q4_K_XL pack does not fit; expert spill to system RAM widens the range. See COST-COMPARE.md.",
        ha="center",
        fontsize=8.3,
        color=MUTED,
        linespacing=1.6,
    )
    fig.tight_layout(rect=[0, 0.09, 1, 0.92])
    out = ASSETS / "gpu-tiers.png"
    fig.savefig(out, dpi=130, facecolor=BG)
    plt.close(fig)
    print("saved:", out)


# ------------------------------------------------------ US/UK vs subscriptions
def usuk_subscriptions():
    kw = 0.45  # measured under load (121.8 tok/s at ~450 W)
    us_rate, uk_rate = 0.18, 0.34  # $/kWh all-in
    hours = np.linspace(0, 24, 241)
    # x = GPU hours/day, y = $ per MONTH → monthly cost = hours × 0.45 kW × 30 d × rate
    us_cost = hours * kw * 30 * us_rate
    uk_cost = hours * kw * 30 * uk_rate

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), gridspec_kw={"width_ratios": [1.55, 1]})
    fig.suptitle(
        "Electricity vs. Claude subscriptions — US & UK",
        color=TEXT,
        fontsize=14.5,
        fontweight="bold",
        y=0.97,
    )

    # -- panel 1: monthly cost curves vs subscription price lines
    ax1.plot(hours, us_cost, color=BLUE, linewidth=2.2, label="US avg ($0.18/kWh)")
    ax1.plot(hours, uk_cost, color=ORANGE, linewidth=2.2, label="UK Ofgem cap (~$0.34/kWh)")
    subs = [(20, "Pro $20/mo"), (100, "Max $100/mo"), (200, "Ultra $200/mo")]
    for y, lbl in subs:
        ax1.axhline(y, color=MUTED, linestyle="--", linewidth=1.3)
        ax1.text(0.35, y + 4, lbl, color=MUTED, fontsize=9, fontweight="bold")
    # break-even markers: x = hours/day where monthly cost equals the plan price.
    # Text placed in clear space (above curves / right-aligned at edge), thin
    # connector arrow back to the dot — avoids curve intersections and axis spill.
    be = [
        (20 / (kw * uk_rate * 30), 20, "UK breaks Pro\nat 4.4 h/day", ORANGE, (5.2, 50), "left"),
        (20 / (kw * us_rate * 30), 20, "US breaks Pro\nat 8.2 h/day", BLUE, (9.8, 60), "left"),
        (100 / (kw * uk_rate * 30), 100, "UK breaks Max\nat 21.8 h/day", ORANGE, (21.3, 112), "right"),
    ]
    for x, y, lbl, c, (tx, ty), ha in be:
        ax1.plot([x], [y], "o", color=c, markersize=7, zorder=5)
        ax1.annotate(
            lbl,
            (x, y),
            xytext=(tx, ty),
            textcoords="data",
            ha=ha,
            va="bottom",
            color=c,
            fontsize=8.8,
            fontweight="bold",
            linespacing=1.3,
            arrowprops={"arrowstyle": "-", "color": c, "linewidth": 1.0, "alpha": 0.7, "shrinkA": 2, "shrinkB": 4},
        )
    ax1.set_xlim(0, 24)
    ax1.set_ylim(0, 225)
    ax1.set_xlabel("GPU load hours per day")
    ax1.set_ylabel("$ per month")
    ax1.set_title("Monthly electricity at each usage level", color=TEXT, fontsize=11.5, pad=8)
    # legend below the axes — never covers curves, price lines, or labels
    ax1.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.13),
        ncol=2,
        fontsize=9,
        facecolor=PANEL,
        edgecolor="#30363d",
        labelcolor=TEXT,
    )
    style(ax1)

    # -- panel 2: GPU-hours one month of subscription buys
    plans = ["Pro\n$20/mo", "Max\n$100/mo", "Ultra\n$200/mo"]
    us_h = [20 / (kw * us_rate), 100 / (kw * us_rate), 200 / (kw * us_rate)]
    uk_h = [20 / (kw * uk_rate), 100 / (kw * uk_rate), 200 / (kw * uk_rate)]
    x = np.arange(3)
    w = 0.34
    b1 = ax2.bar(x - w / 2, us_h, w, color=BLUE, label="US avg")
    b2 = ax2.bar(x + w / 2, uk_h, w, color=ORANGE, label="UK")
    for bars in (b1, b2):
        for b in bars:
            ax2.text(
                b.get_x() + b.get_width() / 2,
                b.get_height() + 45,
                f"{b.get_height():,.0f} h",
                ha="center",
                fontsize=9,
                color=TEXT,
                fontweight="bold",
            )
    ax2.set_xticks(x)
    ax2.set_xticklabels(plans, fontsize=9.5)
    ax2.set_ylabel("GPU hours per month")
    ax2.set_ylim(0, 2900)
    ax2.set_title("What one subscription month buys in GPU time", color=TEXT, fontsize=11.5, pad=8)
    ax2.legend(fontsize=9, facecolor=PANEL, edgecolor="#30363d", labelcolor=TEXT)
    style(ax2)

    fig.text(
        0.5,
        0.015,
        "Measured 0.45 kW under load · US: EIA Nov 2026 average 18.17¢/kWh · UK: Ofgem cap Oct–Dec 2026, ~$0.34/kWh all-in (FX 1.295 USD/GBP).\n"
        "Subscriptions carry hidden 5-hour/weekly caps; the electricity column buys unlimited tokens on a local 35B MoE — quality differs (see head-to-head above).",
        ha="center",
        fontsize=8.3,
        color=MUTED,
        linespacing=1.6,
    )
    fig.tight_layout(rect=[0, 0.09, 1, 0.92])
    out = ASSETS / "usuk-subscriptions.png"
    fig.savefig(out, dpi=130, facecolor=BG)
    plt.close(fig)
    print("saved:", out)


# ============================================================================
# Charts rebuilt from the repo's canonical figures (dark theme, matplotlib).
# These replace the five ad-hoc antv renders whose parameters were never
# persisted, so every chart in assets/ is now reproducible from this file.
# ============================================================================

WALL_W = 450  # authoritative wall draw under load (COST-COMPARE.md:21)
KW = 0.45  # kW under load
DECODE_Q4 = 121.8  # UD-Q4_K_XL, Dec 7 pass (results/results.json)
DECODE_GSQ = 171.4  # GSQ-RCO-IQ3_XXS, Dec 8-9 7-run mean
PREFILL_Q4 = 3606
PREFILL_GSQ = 3903


# ---------------------------------------------------------------- power breakdown
def power_breakdown():
    """Donut: where the 450 W wall draw goes."""
    labels = [
        "GPU (RTX 3080 TGP)",
        "CPU (Ryzen 7 9700X PPT)",
        "Board + RAM + SSD + fans",
        "Residual (rated DC vs wall)",
    ]
    watts = [320, 88, 40, 2]
    colors = [GREEN, BLUE, ORANGE, PURPLE]

    fig, ax = plt.subplots(figsize=(7.2, 5.4))
    wedges, _ = ax.pie(
        watts,
        colors=colors,
        startangle=90,
        counterclock=False,
        wedgeprops={"width": 0.42, "edgecolor": BG, "linewidth": 2},
    )
    for w, lbl, wt in zip(wedges, labels, watts):
        ang = (w.theta2 + w.theta1) / 2
        x, y = np.cos(np.deg2rad(ang)), np.sin(np.deg2rad(ang))
        ax.text(
            1.28 * x,
            1.28 * y,
            f"{lbl}\n{wt} W ({wt / WALL_W:.1%})",
            ha="center",
            va="center",
            color=TEXT,
            fontsize=9.5,
            fontweight="bold",
        )
    ax.text(0, 0.06, f"{WALL_W} W", ha="center", va="center", color=TEXT, fontsize=19, fontweight="bold")
    ax.text(0, -0.16, "wall draw under load", ha="center", va="center", color=MUTED, fontsize=9.5)
    ax.set_title("Where the 450 W wall draw goes", color=TEXT, fontsize=13.5, fontweight="bold", pad=14)
    fig.text(
        0.5,
        0.02,
        "Component wattages are rated values (TGP/PPT); 450 W is the authoritative wall figure carried by COST-COMPARE.md and RESULTS.md.",
        ha="center",
        fontsize=8.3,
        color=MUTED,
    )
    fig.tight_layout(rect=[0, 0.06, 1, 1])
    out = ASSETS / "power-breakdown.png"
    fig.savefig(out, dpi=130, facecolor=BG)
    plt.close(fig)
    print("saved:", out)


# ---------------------------------------------------------------- decode compare
def decode_compare():
    """UD-Q4_K_XL vs GSQ-RCO-IQ3_XXS: decode and prefill."""
    models = ["UD-Q4_K_XL\n(Dec 7)", "GSQ-RCO-IQ3_XXS\n(Dec 8-9)"]
    x = np.arange(2)
    w = 0.5

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 5.0))
    fig.suptitle(
        "Build comparison — UD-Q4_K_XL vs GSQ-RCO-IQ3_XXS", color=TEXT, fontsize=14.5, fontweight="bold", y=0.97
    )

    dec = [DECODE_Q4, DECODE_GSQ]
    b1 = ax1.bar(x, dec, w, color=[MUTED, GREEN], edgecolor="none")
    for b, v in zip(b1, dec):
        ax1.text(
            b.get_x() + b.get_width() / 2, v + 4, f"{v:.1f}", ha="center", color=TEXT, fontsize=11, fontweight="bold"
        )
    ax1.set_xticks(x)
    ax1.set_xticklabels(models, fontsize=9.5)
    ax1.set_ylabel("decode tok/s")
    ax1.set_ylim(0, 205)
    ax1.set_title(f"Generation — +{(DECODE_GSQ / DECODE_Q4 - 1):.1%}", color=TEXT, fontsize=11.5, pad=8)
    style(ax1)

    pre = [PREFILL_Q4, PREFILL_GSQ]
    b2 = ax2.bar(x, pre, w, color=[MUTED, BLUE], edgecolor="none")
    for b, v in zip(b2, pre):
        ax2.text(
            b.get_x() + b.get_width() / 2, v + 70, f"{v:,}", ha="center", color=TEXT, fontsize=11, fontweight="bold"
        )
    ax2.set_xticks(x)
    ax2.set_xticklabels(models, fontsize=9.5)
    ax2.set_ylabel("prefill tok/s")
    ax2.set_ylim(0, 4500)
    ax2.set_title(f"Prompt processing — +{(PREFILL_GSQ / PREFILL_Q4 - 1):.1%}", color=TEXT, fontsize=11.5, pad=8)
    style(ax2)

    fig.text(
        0.5,
        0.02,
        "Build comparison, not a repeat measurement: the baseline is one pass (3 samples x 512 tokens), the comparison is 7 runs (21 samples x 256 tokens).\n"
        "Shorter generations carry more ramp-up, which biases the newer figure down — so +40.7% is conservative on that axis.",
        ha="center",
        fontsize=8.3,
        color=MUTED,
        linespacing=1.6,
    )
    fig.tight_layout(rect=[0, 0.10, 1, 0.92])
    out = ASSETS / "decode-compare.png"
    fig.savefig(out, dpi=130, facecolor=BG)
    plt.close(fig)
    print("saved:", out)


# ---------------------------------------------------------------- cost per MTok
def cost_per_mtok():
    """Local electricity cost per 1M output tokens vs Claude API, by region."""
    regions = ["US national avg", "UK (Ofgem cap)", "Norway Dec (Oslo)"]
    q4 = [0.19, 0.35, 0.36]  # 1.03 kWh/MTok at each all-in rate
    gsq = [0.13, 0.25, 0.26]  # 0.73 kWh/MTok
    x = np.arange(len(regions))
    w = 0.36

    fig, ax = plt.subplots(figsize=(9.0, 5.2))
    b1 = ax.bar(x - w / 2, q4, w, color=MUTED, label="UD-Q4_K_XL (1.03 kWh/MTok)")
    b2 = ax.bar(x + w / 2, gsq, w, color=GREEN, label="GSQ-RCO-IQ3_XXS (0.73 kWh/MTok)")
    for bars in (b1, b2):
        for b in bars:
            ax.text(
                b.get_x() + b.get_width() / 2,
                b.get_height() + 0.012,
                f"${b.get_height():.2f}",
                ha="center",
                color=TEXT,
                fontsize=10,
                fontweight="bold",
            )

    ax.axhline(10.0, color=ORANGE, linestyle="--", linewidth=1.4)
    ax.text(
        len(regions) - 0.42,
        10.0,
        "Claude Sonnet 5.5 API — $10/MTok",
        color=ORANGE,
        fontsize=9.5,
        fontweight="bold",
        va="bottom",
        ha="right",
    )
    ax.set_xticks(x)
    ax.set_xticklabels(regions, fontsize=10)
    ax.set_ylabel("$ per 1M output tokens")
    ax.set_ylim(0, 12.5)
    ax.set_title(
        "Electricity cost per 1M output tokens — local rig vs Claude API",
        color=TEXT,
        fontsize=13.5,
        fontweight="bold",
        pad=12,
    )
    ax.legend(fontsize=9.5, facecolor=PANEL, edgecolor="#30363d", labelcolor=TEXT, loc="upper left")
    style(ax)

    fig.text(
        0.5,
        0.02,
        "Measured 0.45 kW under load. Rates: US EIA Nov 2026 avg $0.18/kWh · UK Ofgem cap ~$0.34/kWh (FX 1.295) · Norway Dec NO1 ~3.50 NOK/kWh (FX 9.95).\n"
        "Marginal energy cost only — excludes hardware amortization. Local is 28-76x cheaper than Sonnet 5.5 on these rates.",
        ha="center",
        fontsize=8.3,
        color=MUTED,
        linespacing=1.6,
    )
    fig.tight_layout(rect=[0, 0.10, 1, 1])
    out = ASSETS / "cost-per-mtok.png"
    fig.savefig(out, dpi=130, facecolor=BG)
    plt.close(fig)
    print("saved:", out)


# ---------------------------------------------------------------- monthly vs Claude
def monthly_vs_claude():
    """Norway monthly electricity by GPU load hours vs Claude Pro / Max."""
    rates = [("Dec 2026, NO1 Oslo", 3.50, ORANGE), ("2026 avg, NO1", 2.11, BLUE), ("Dec 2026, NO4 Tromsø", 0.71, GREEN)]
    hours = np.linspace(0, 24, 241)

    fig, ax = plt.subplots(figsize=(9.5, 5.4))
    for lbl, rate, c in rates:
        ax.plot(hours, hours * KW * 30 * rate, color=c, linewidth=2.2, label=lbl)

    for y, lbl in [(199, "Claude Pro 199 NOK/mo"), (995, "Claude Max 995 NOK/mo")]:
        ax.axhline(y, color=MUTED, linestyle="--", linewidth=1.3)
        ax.text(0.4, y + 18, lbl, color=MUTED, fontsize=9, fontweight="bold")

    # break-even vs Pro for the December Oslo rate
    be_x = 199 / (KW * 30 * 3.50)
    ax.plot([be_x], [199], "o", color=ORANGE, markersize=7, zorder=5)
    ax.annotate(
        f"Dec NO1 breaks Pro\nat {be_x:.1f} h/day",
        (be_x, 199),
        xytext=(be_x + 2.2, 330),
        color=ORANGE,
        fontsize=9,
        fontweight="bold",
        linespacing=1.3,
        arrowprops={"arrowstyle": "-", "color": ORANGE, "linewidth": 1.0, "alpha": 0.7},
    )

    ax.set_xlim(0, 24)
    ax.set_ylim(0, 1150)
    ax.set_xlabel("GPU load hours per day")
    ax.set_ylabel("NOK per month")
    ax.set_title(
        "Norway electricity bill vs Claude subscriptions", color=TEXT, fontsize=13.5, fontweight="bold", pad=12
    )
    ax.legend(fontsize=9.5, facecolor=PANEL, edgecolor="#30363d", labelcolor=TEXT, loc="upper left")
    style(ax)

    fig.text(
        0.5,
        0.02,
        "0.45 kW under load x 30 days x all-in rate. All-in = spot x 1.25 (VAT) + ~40 ore grid fee/consumption tax (elspot.nu, FX 9.95 NOK/USD).\n"
        "Even December Oslo at 8 h/day (378 NOK) is under half of Claude Pro; NO4 or the 2026 average costs pocket change at any usage.",
        ha="center",
        fontsize=8.3,
        color=MUTED,
        linespacing=1.6,
    )
    fig.tight_layout(rect=[0, 0.10, 1, 1])
    out = ASSETS / "monthly-vs-claude.png"
    fig.savefig(out, dpi=130, facecolor=BG)
    plt.close(fig)
    print("saved:", out)


# ---------------------------------------------------------------- GPU tiers decode
def gpu_tiers_decode():
    """Decode throughput across GPU tiers, measured vs estimated."""
    labels = ["RTX 3080\n12 GB", "RTX 3060\n12 GB", "RTX 3060 Ti\n8 GB", "RTX 3060\n8 GB", "RTX 3050\n8 GB"]
    mid = [121.8, 55, 35, 30, 25]
    err = [0, 5, 10, 10, 10]
    measured = [True, False, False, False, False]
    colors = [GREEN, ORANGE, ORANGE, ORANGE, ORANGE]
    x = np.arange(len(labels))

    fig, ax = plt.subplots(figsize=(10.0, 5.2))
    bars = ax.bar(x, mid, 0.55, color=colors, edgecolor=BG, hatch=["" if m else "///" for m in measured])
    ax.errorbar(x, mid, yerr=err, color=TEXT, capsize=4, linewidth=1.2)
    for b, v, m in zip(bars, mid, measured):
        tag = "measured" if m else "estimated"
        ax.text(
            b.get_x() + b.get_width() / 2,
            v + err[list(mid).index(v)] + 9,
            f"{v:g}\n{tag}",
            ha="center",
            color=TEXT,
            fontsize=9,
            fontweight="bold",
            linespacing=1.4,
        )

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9.5)
    ax.set_ylabel("decode tok/s")
    ax.set_ylim(0, 165)
    ax.set_title(
        "Decode throughput across GPU tiers — Qwen4-35B-A3B Q4", color=TEXT, fontsize=13.5, fontweight="bold", pad=12
    )
    style(ax)

    fig.text(
        0.5,
        0.02,
        "RTX 3080 measured on this rig; the rest are extrapolations from COST-COMPARE.md (hatched). Ranges: 3060 12 GB ~50-60, 3060 Ti ~25-45, 3060 8 GB ~20-40, 3050 ~15-35 tok/s.\n"
        "8 GB cards spill experts to RAM over PCIe, so decode can land anywhere in the range.",
        ha="center",
        fontsize=8.3,
        color=MUTED,
        linespacing=1.6,
    )
    fig.tight_layout(rect=[0, 0.10, 1, 1])
    out = ASSETS / "gpu-tiers-decode.png"
    fig.savefig(out, dpi=130, facecolor=BG)
    plt.close(fig)
    print("saved:", out)


if __name__ == "__main__":
    latency_anatomy()
    vram_budget()
    disk_bench()
    gpu_tiers()
    usuk_subscriptions()
    power_breakdown()
    decode_compare()
    cost_per_mtok()
    monthly_vs_claude()
    gpu_tiers_decode()
