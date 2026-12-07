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


if __name__ == "__main__":
    latency_anatomy()
    vram_budget()
    disk_bench()
    gpu_tiers()
