"""Render the Strata speed-test dashboard PNG from results.json."""

from __future__ import annotations

import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

HERE = Path(__file__).parent
# Canonical, tracked benchmark data. scripts/results.json is a gitignored
# scratch file that can shadow this path; preferring it would render whatever
# the last local run happened to leave behind (e.g. a GSQ pass) under the
# UD-Q4_K_XL header below. Canonical wins; the scratch file is a fallback only.
RESULTS = HERE.parent / "results" / "results.json"
if not RESULTS.exists():
    RESULTS = HERE / "results.json"
R = json.loads(RESULTS.read_text())
OUT = HERE.parent / "assets" / "strata-speed-test.png"

BG = "#0d1117"
PANEL = "#161b22"
TEXT = "#e6edf3"
MUTED = "#8b949e"
GREEN = "#76b900"  # NVIDIA green
BLUE = "#58a6ff"
ORANGE = "#f78166"
PURPLE = "#bc8cff"

dec = R["phases"]["decode"]
pre = R["phases"]["prefill"]
conc = R["phases"]["concurrency"]
gpu = R["gpu_after_bench"]
health = R["health"]

dec_tps = [d["engine_decode_tps"] for d in dec]
dec_avg = statistics.mean(dec_tps)
spec = [d["spec_accept_rate"] for d in dec]
spec_avg = statistics.mean(spec)
pre_sizes = [p["prompt_tokens"] for p in pre]
pre_tps = [p["engine_prefill_tps"] for p in pre]
pre_ttft = [p["ttft_s"] for p in pre]
conc_tps = conc["per_request_tps"]

plt.rcParams.update(
    {
        "figure.facecolor": BG,
        "axes.facecolor": PANEL,
        "savefig.facecolor": BG,
        "text.color": TEXT,
        "axes.labelcolor": TEXT,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "axes.edgecolor": "#30363d",
        "font.family": "Segoe UI",
    }
)

fig = plt.figure(figsize=(16, 9.6))
gs = GridSpec(
    3,
    2,
    figure=fig,
    height_ratios=[0.62, 1.5, 1.5],
    hspace=0.42,
    wspace=0.22,
    left=0.055,
    right=0.965,
    top=0.86,
    bottom=0.135,
)

# ---------- header ----------
fig.text(0.055, 0.955, "Qwen4-35B-A3B — Local LLM Speed Test", fontsize=25, fontweight="bold", color=TEXT)
fig.text(
    0.055,
    0.912,
    "NVIDIA RTX 3080 12 GB  ·  AMD Ryzen 7 9700X (8C/16T)  ·  64 GB RAM  ·  NVMe storage"
    "   |   Strata 0.1.75.1 · CUDA 13.0 · December 7, 2026",
    fontsize=12.5,
    color=MUTED,
)

# ---------- stat callouts ----------
stats = [
    (f"{dec_avg:.0f}", "tok/s generation", f"decode avg of 3 runs ({min(dec_tps):.0f}–{max(dec_tps):.0f})"),
    (f"{max(pre_tps):,.0f}", "tok/s prompt processing", f"at {pre_sizes[-1]:,}-token prompt"),
    (f"{spec_avg * 100:.0f}%", "speculative acceptance", "MTP draft model, spec = 3"),
    (
        f"{gpu['vram_used_mib'] / 1024:.1f} / {gpu['vram_total_mib'] / 1024:.1f}",
        "GB VRAM used",
        f"GPU {gpu['util_pct']}% utilized during bench",
    ),
]
for i, (big, label, sub) in enumerate(stats):
    x = 0.055 + i * 0.235
    fig.text(x, 0.845, big, fontsize=21, fontweight="bold", color=GREEN if i % 2 == 0 else BLUE)
    fig.text(x, 0.812, label, fontsize=11, color=TEXT)
    fig.text(x, 0.786, sub, fontsize=9, color=MUTED)

# ---------- Panel A: decode speed ----------
ax = fig.add_subplot(gs[1, 0])
bars = ax.bar(
    [f"run {i + 1}" for i in range(3)], dec_tps, width=0.55, color=[GREEN, "#8ac438", "#9ed44f"], edgecolor="none"
)
ax.axhline(dec_avg, color=ORANGE, linestyle="--", linewidth=1.6)
ax.text(-0.42, max(dec_tps) * 1.13, f"avg {dec_avg:.1f} tok/s", color=ORANGE, fontsize=11, fontweight="bold", ha="left")
for b, v in zip(bars, dec_tps):
    ax.text(
        b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.1f}", ha="center", fontsize=11.5, color=TEXT, fontweight="bold"
    )
ax.set_title("Generation speed (decode)", fontsize=14, fontweight="bold", color=TEXT, pad=10)
ax.set_ylabel("tokens / second", fontsize=10.5)
ax.set_ylim(0, max(dec_tps) * 1.22)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", color="#30363d", linewidth=0.6, alpha=0.5)
ax.set_axisbelow(True)

# ---------- Panel B: prefill scaling + TTFT ----------
ax = fig.add_subplot(gs[1, 1])
x = range(len(pre))
bars = ax.bar(x, pre_tps, width=0.55, color=BLUE, edgecolor="none")
ax.set_xticks(list(x))
ax.set_xticklabels([f"{s:,}" for s in pre_sizes], fontsize=10)
ax.set_xlabel("prompt size (tokens)", fontsize=10.5)
ax.set_ylabel("prompt processing (tok/s)", fontsize=10.5, color=BLUE)
ax.tick_params(axis="y", labelcolor=BLUE)
for b, v in zip(bars, pre_tps):
    ax.text(
        b.get_x() + b.get_width() / 2, v + 60, f"{v:,.0f}", ha="center", fontsize=10.5, color=TEXT, fontweight="bold"
    )
ax2 = ax.twinx()
ax2.plot(x, pre_ttft, color=ORANGE, marker="o", linewidth=2, markersize=6)
ax2.set_ylabel("time to first token (s)", fontsize=10.5, color=ORANGE)
ax2.tick_params(axis="y", labelcolor=ORANGE)
ax2.set_ylim(0, max(pre_ttft) * 1.35)
ax.set_xlim(-0.55, 3.7)
for xi, v in zip(x, pre_ttft):
    ax2.annotate(
        f"{v:.2f}s", (xi, v), textcoords="offset points", xytext=(0, 9), ha="center", fontsize=9.5, color=ORANGE
    )
ax.set_title("Prompt processing & time-to-first-token", fontsize=14, fontweight="bold", color=TEXT, pad=10)
ax.set_ylim(0, max(pre_tps) * 1.25)
ax.spines[["top"]].set_visible(False)
ax2.spines[["top"]].set_visible(False)
ax.grid(axis="y", color="#30363d", linewidth=0.6, alpha=0.5)
ax.set_axisbelow(True)

# ---------- Panel C: speculative acceptance ----------
ax = fig.add_subplot(gs[2, 0])
bars = ax.bar([f"run {i + 1}" for i in range(3)], [s * 100 for s in spec], width=0.55, color=PURPLE, edgecolor="none")
ax.axhline(spec_avg * 100, color=ORANGE, linestyle="--", linewidth=1.6)
ax.text(-0.42, 92, f"avg {spec_avg * 100:.0f}%", color=ORANGE, fontsize=11, fontweight="bold", ha="left")
for b, v in zip(bars, spec):
    ax.text(
        b.get_x() + b.get_width() / 2,
        v * 100 + 1.6,
        f"{v * 100:.0f}%",
        ha="center",
        fontsize=11.5,
        color=TEXT,
        fontweight="bold",
    )
ax.set_title("Speculative decoding (MTP) — draft tokens accepted", fontsize=14, fontweight="bold", color=TEXT, pad=10)
ax.set_ylabel("% of draft tokens accepted", fontsize=10.5)
ax.set_ylim(0, 100)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", color="#30363d", linewidth=0.6, alpha=0.5)
ax.set_axisbelow(True)
ax.text(
    0.02,
    -0.16,
    "The engine drafts tokens with a built-in MTP head; accepted drafts multiply decode speed.",
    transform=ax.transAxes,
    fontsize=9,
    color=MUTED,
)

# ---------- Panel D: concurrency ----------
ax = fig.add_subplot(gs[2, 1])
bars = ax.bar([f"req {i + 1}" for i in range(4)], conc_tps, width=0.55, color=GREEN, edgecolor="none")
ax.axhline(dec_avg, color=MUTED, linestyle=":", linewidth=1.6)
ax.text(
    -0.42,
    max(max(conc_tps), dec_avg) * 1.14,
    f"single-stream avg {dec_avg:.0f} tok/s",
    color=MUTED,
    fontsize=9.5,
    ha="left",
)
for b, v in zip(bars, conc_tps):
    ax.text(b.get_x() + b.get_width() / 2, v + 2, f"{v:.0f}", ha="center", fontsize=11, color=TEXT, fontweight="bold")
ax.set_title(
    f"4 parallel requests — per-request speed holds ({conc['aggregate_tps']:.0f} tok/s aggregate)",
    fontsize=14,
    fontweight="bold",
    color=TEXT,
    pad=10,
)
ax.set_ylabel("tokens / second (engine)", fontsize=10.5)
ax.set_ylim(0, max(max(conc_tps), dec_avg) * 1.25)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", color="#30363d", linewidth=0.6, alpha=0.5)
ax.set_axisbelow(True)
ax.text(
    0.02,
    -0.16,
    "The engine queues parallel streams; each request still decodes at full single-stream speed.",
    transform=ax.transAxes,
    fontsize=9,
    color=MUTED,
)

# ---------- footer cards ----------
fig.text(0.055, 0.075, "MODEL", fontsize=10, fontweight="bold", color=GREEN)
fig.text(
    0.055,
    0.048,
    "Qwen4-35B-A3B UD-Q4_K_XL  ·  Mixture-of-Experts: 35B total / 3B active  ·  "
    f"{health['max_context']:,} context  ·  KV cache int8  ·  vision enabled",
    fontsize=10,
    color=TEXT,
)
fig.text(
    0.055,
    0.022,
    "Engine: Strata 0.1.75.1 (CUDA 13.0)  ·  MTP speculative decoding (spec=3)  ·  "
    "expert cache: auto  ·  prefill batch 4096  ·  loopback-only API",
    fontsize=9,
    color=MUTED,
)
fig.text(0.60, 0.075, "HARDWARE", fontsize=10, fontweight="bold", color=BLUE)
fig.text(
    0.60,
    0.048,
    "GPU: RTX 3080 12 GB (driver 621.47)  ·  CPU: Ryzen 7 9700X 8C/16T  ·  RAM: 64 GB",
    fontsize=9.5,
    color=TEXT,
)
fig.text(
    0.60,
    0.022,
    "Storage: all-NVMe (Kingston) — OS 1 TB, models 2 TB  ·  ~9.7 GB of the model resident in VRAM",
    fontsize=9,
    color=MUTED,
)

fig.savefig(OUT, dpi=150)
print("saved:", OUT)
