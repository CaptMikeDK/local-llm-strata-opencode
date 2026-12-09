"""Verify that documented figures match the benchmark data.

Catches the failure mode commit f979171 introduced: results/results.json was
overwritten with a later UD-Q4 pass (decode 124.5, prefill 3644) while the
docs still recorded the December 7 figures (121.8 / 3606), and nothing
detected the divergence. The benchmark tables now live in README.md.

Text-based only — no matplotlib, no rendering. That is deliberate:
scripts/chart.py forces font.family "Segoe UI", a proprietary Microsoft font
that does not exist on GitHub's Ubuntu runners, so regenerating the PNGs in
CI would silently fall back to DejaVu Sans and emit different bytes on every
run. Comparing rendered output would therefore fail permanently on false
positives. This checks the numbers the charts are built from instead.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RESULTS = json.loads((ROOT / "results" / "results.json").read_text(encoding="utf-8"))
README_MD = (ROOT / "README.md").read_text(encoding="utf-8")
EXTRA = (ROOT / "scripts" / "extra_charts.py").read_text(encoding="utf-8")
CHART = (ROOT / "scripts" / "chart.py").read_text(encoding="utf-8")

failures: list[str] = []
checks = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global checks
    checks += 1
    if ok:
        print(f"  OK   {label}")
    else:
        print(f"  FAIL {label}" + (f"  ({detail})" if detail else ""))
        failures.append(label)


def check_literal(label: str, haystack: str, needle: str) -> None:
    check(label, needle in haystack, f"missing {needle!r}")


# ---------------------------------------------------------------- derive truth
dec_runs = RESULTS["phases"]["decode"]
dec_tps = [d["engine_decode_tps"] for d in dec_runs]
dec_avg = round(sum(dec_tps) / len(dec_tps), 1)

pre_runs = RESULTS["phases"]["prefill"]
pre_pairs = [(p["prompt_tokens"], p["engine_prefill_tps"]) for p in pre_runs]
pre_peak = max(t for _, t in pre_pairs)

spec = [d["spec_accept_rate"] for d in dec_runs]
spec_avg_pct = round(sum(spec) / len(spec) * 100)

vram_mib = RESULTS["gpu_after_load"]["vram_used_mib"]
vram_gb = round(vram_mib / 1024, 1)
vram_total_gb = round(RESULTS["gpu_after_load"]["vram_total_mib"] / 1024, 1)

print(f"source of truth: results/results.json")
print(f"  decode {dec_tps} -> avg {dec_avg}")
print(f"  prefill peak {pre_peak}")
print(f"  spec avg {spec_avg_pct}%   vram {vram_gb}/{vram_total_gb} GB")
print()

# ------------------------------------------------------- README.md documents
print("README.md:")
for i, v in enumerate(dec_tps, 1):
    check_literal(f"decode run {i} = {v}", README_MD, f"| {i} | {v} |")
check_literal(f"decode average = {dec_avg}", README_MD, f"**{dec_avg}**")

for tokens, tps in pre_pairs:
    check_literal(f"prefill {tokens:,} -> {round(tps):,}", README_MD, f"{round(tps):,}")

check_literal(f"speculative acceptance avg {spec_avg_pct}%", README_MD, f"avg {spec_avg_pct}%")
check_literal(f"VRAM {vram_gb}/{vram_total_gb} GB", README_MD, f"{vram_gb} / {vram_total_gb} GB")
check_literal(f"baseline decode {dec_avg} tok/s in comparison table", README_MD, f"{dec_avg} tok/s")
print()

# ------------------------------------------- extra_charts.py constants agree
print("scripts/extra_charts.py constants:")
check_literal(f"DECODE_Q4 = {dec_avg}", EXTRA, f"DECODE_Q4 = {dec_avg}")
check_literal(f"PREFILL_Q4 = {round(pre_peak)}", EXTRA, f"PREFILL_Q4 = {round(pre_peak)}")
print()

# ------------------------------------------------ chart.py prose agrees
print("scripts/chart.py prose:")
check_literal(f"footer VRAM ~{vram_gb} GB", CHART, f"~{vram_gb} GB")
print()

# ------------------------------------------------------------------- verdict
print(f"{checks - len(failures)}/{checks} checks passed")
if failures:
    print(f"\nDRIFT DETECTED — {len(failures)} inconsistency(ies):")
    for f in failures:
        print(f"  - {f}")
    print("\nRegenerate the charts, or correct the figure that is wrong.")
    sys.exit(1)

print("PASS: documented figures match the benchmark data")
sys.exit(0)
