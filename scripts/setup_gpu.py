#!/usr/bin/env python3
"""Pick and install the right local model for YOUR GPU.

Detects your NVIDIA card via nvidia-smi, matches it against the measured /
estimated profiles in this repo, and tells you exactly which model pack to run,
with the engine flags and expected speed. Then hands you the Strata commands.

Usage:
    python scripts/setup_gpu.py            # detect + recommend
    python scripts/setup_gpu.py --launch   # ...and start the guided Strata flow

No model is downloaded by this script — it points Strata's own guided downloader
at the right pack (see HOWTO.md, "Getting models into Strata").
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys

# --------------------------------------------------------------------------
# GPU profiles.  "measured" = benchmarked in this repo; "estimated" = spec
# extrapolation (see COST-COMPARE.md).  VRAM in GiB.
# --------------------------------------------------------------------------
PROFILES = [
    {
        "match": ("3080", 12),
        "card": "RTX 3080 12 GB",
        "status": "measured",
        "pack": "qwen4-35b-a3b-ud-q4_k_xl",
        "decode": "121.8 tok/s",
        "prefill": "3,606 tok/s",
        "ttft": "0.47 s",
        "vram": "9.7 / 12 GB resident",
        "power": "320 W TGP (~450 W wall)",
        "flags": [
            "--max-context 131072",
            "--kv int8",
            "--kv-resident 16384",
            "--prefill 4096",
            "--expert-cache auto",
            "--spec 3 --spec-min-p 0.5",
            "--vram-reserve-mib 2048",
            "--vision",
        ],
        "note": "The setup this repo benchmarks. Comfortable fit, 131K context.",
    },
    {
        "match": ("3060", 12),
        "card": "RTX 3060 12 GB",
        "status": "estimated",
        "pack": "qwen4-35b-a3b-ud-q4_k_xl",
        "decode": "~50-60 tok/s",
        "prefill": "~1,400-1,500 tok/s",
        "ttft": "~1.0 s short / ~4.5 s @6.9K",
        "vram": "tight — lower --kv-resident",
        "power": "170 W TGP",
        "flags": [
            "--max-context 65536",
            "--kv int8",
            "--kv-resident 8192",
            "--prefill 2048",
            "--expert-cache auto",
            "--spec 3 --spec-min-p 0.5",
            "--vram-reserve-mib 2048",
        ],
        "note": "Pack fits but tight. Drop --kv-resident to 8192, keep context moderate.",
    },
    {
        "match": ("3060 ti", 8),
        "card": "RTX 3060 Ti 8 GB",
        "status": "estimated (35B) — 180B path measured",
        "pack": "qwen4-35b-a3b-ud-q4_k_xl  (Q4_K_XL does NOT fit; RAM spill)",
        "decode": "~25-45 tok/s (est., RAM spill)",
        "prefill": "~900-1,300 tok/s (est.)",
        "ttft": "~1.2 s short (est.)",
        "vram": "8 GB — experts spill to system RAM",
        "power": "170 W TGP",
        "flags": [
            "--max-context 65536",
            "--kv int8",
            "--kv-resident 4096",
            "--prefill 2048",
            "--expert-cache auto",
            "--spec 3 --spec-min-p 0.5",
            "--vram-reserve-mib 1536",
        ],
        "note": "Q4_K_XL does NOT fit in 8 GB — use expert spill to RAM. The same "
        "Strata + RAM-offload stack is MEASURED running a 180B MoE on this card at "
        "52-82 tok/s (emoubarak/strata-flash-next-egpu), so the path is proven even "
        "though the 35B figure here is an estimate.",
    },
    {
        "match": ("3060", 8),
        "card": "RTX 3060 8 GB",
        "status": "estimated",
        "pack": "smaller quant / compact pack (Q4_K_XL does not fit)",
        "decode": "~20-40 tok/s",
        "prefill": "~800-1,200 tok/s",
        "ttft": "~1.3 s short / ~6 s @6.9K",
        "vram": "8 GB — wide range, RAM-speed dependent",
        "power": "170 W TGP",
        "flags": [
            "--max-context 32768",
            "--kv int8",
            "--kv-resident 4096",
            "--prefill 2048",
            "--expert-cache auto",
            "--spec 3 --spec-min-p 0.5",
            "--vram-reserve-mib 1536",
        ],
        "note": "Use a smaller quant or let Strata spill MoE experts to system RAM. "
        "Decode lands anywhere in ~20-40 tok/s depending on RAM speed.",
    },
    {
        "match": ("3050", 8),
        "card": "RTX 3050 8 GB",
        "status": "estimated",
        "pack": "smaller quant / compact pack (Q4_K_XL does not fit)",
        "decode": "~15-35 tok/s",
        "prefill": "~600-900 tok/s",
        "ttft": "~1.5 s short / ~7 s @6.9K",
        "vram": "8 GB — experts spill to system RAM",
        "power": "130 W TGP",
        "flags": [
            "--max-context 32768",
            "--kv int8",
            "--kv-resident 4096",
            "--prefill 2048",
            "--expert-cache auto",
            "--spec 3 --spec-min-p 0.5",
            "--vram-reserve-mib 1536",
        ],
        "note": "A step below the 3060 8 GB (224 GB/s vs 240, 2,560 vs 3,584 cores). "
        "Q4_K_XL does NOT fit — use a smaller quant or spill experts to RAM. Fine for "
        "chat and light coding; not for heavy agentic runs. The 6 GB 3050 (168 GB/s, "
        "70 W) is weaker still — drop to a 7-9B dense model instead.",
    },
]

# Generic fallbacks by VRAM bucket when the exact card isn't in the table.
FALLBACK = [
    (
        12,
        "12 GB+",
        "qwen4-35b-a3b-ud-q4_k_xl",
        "30-35B MoE Q4 fits (~10 GB resident). Start from the 3080 flags, lower --kv-resident if you OOM.",
    ),
    (
        8,
        "8 GB",
        "a smaller quant or 7-14B dense Q4",
        "Q4_K_XL 35B pack does not fit. Drop the quant, shrink context, or spill experts to system RAM.",
    ),
    (
        0,
        "<8 GB",
        "a 7-9B dense Q4 or smaller",
        "Below 8 GB, stick to 7-9B dense models at Q4. The 35B MoE needs RAM spill.",
    ),
]


def detect_gpus() -> list[dict]:
    """Return [{'name': str, 'vram_gib': float}, ...] via nvidia-smi."""
    if shutil.which("nvidia-smi") is None:
        return []
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (subprocess.TimeoutExpired, OSError):
        return []
    gpus = []
    for line in out.stdout.strip().splitlines():
        if "," not in line:
            continue
        name, mib = [p.strip() for p in line.split(",", 1)]
        try:
            gpus.append({"name": name, "vram_gib": round(int(mib) / 1024, 1)})
        except ValueError:
            continue
    return gpus


def recommend(name: str, vram_gib: float) -> dict | None:
    low = name.lower()
    for p in PROFILES:
        key, gb = p["match"]
        if key in low and abs(vram_gib - gb) <= 1.5:
            return p
    # VRAM-bucket fallback
    for threshold, label, pack, note in FALLBACK:
        if vram_gib >= threshold:
            return {
                "card": f"{name} ({label} class)",
                "status": "generic recommendation",
                "pack": pack,
                "decode": "—",
                "prefill": "—",
                "ttft": "—",
                "vram": f"{vram_gib} GB",
                "power": "—",
                "flags": ["--kv int8", "--expert-cache auto", "--spec 3"],
                "note": note,
            }
    return None


def print_recommendation(p: dict) -> None:
    print()
    print(f"  Card      : {p['card']}")
    print(f"  Status    : {p['status']}")
    print(f"  Model pack: {p['pack']}")
    print(f"  Decode    : {p['decode']}")
    print(f"  Prefill   : {p['prefill']}")
    print(f"  TTFT      : {p['ttft']}")
    print(f"  VRAM      : {p['vram']}")
    print(f"  Power     : {p['power']}")
    print(f"  Flags     : {' '.join(p['flags'])}")
    print()
    print(f"  Note: {p['note']}")
    print()


def main() -> int:
    ap = argparse.ArgumentParser(description="Recommend + install the right model for your GPU.")
    ap.add_argument("--launch", action="store_true", help="start Strata's guided flow after showing the recommendation")
    args = ap.parse_args()

    print("=" * 72)
    print("  setup_gpu — pick the right local model for your GPU")
    print("=" * 72)

    gpus = detect_gpus()
    if not gpus:
        print("\n  ! nvidia-smi not found or returned nothing.")
        print("    Pick a profile manually from COST-COMPARE.md, or run on a")
        print("    machine with an NVIDIA driver installed.")
        return 1

    print(f"\n  Detected {len(gpus)} GPU(s):")
    for g in gpus:
        print(f"    - {g['name']}  ({g['vram_gib']} GB)")

    primary = gpus[0]
    rec = recommend(primary["name"], primary["vram_gib"])
    if rec is None:
        print("\n  ! No recommendation for this card. See COST-COMPARE.md VRAM tiers.")
        return 1

    print(f"\n  Primary GPU: {primary['name']} ({primary['vram_gib']} GB)")
    print_recommendation(rec)

    print("  Next steps (Strata's guided downloader handles the pack):")
    print("    1. strata launch          # guided: pick the model above -> tune -> serve")
    print("    2. strata connect opencode # wire OpenCode to the local engine")
    print("    Full guide: HOWTO.md")

    if args.launch:
        if shutil.which("strata") is None:
            print("\n  ! 'strata' not on PATH — install it first (HOWTO.md, step 1).")
            return 1
        print("\n  Starting Strata guided flow...")
        return subprocess.call(["strata", "launch"])

    return 0


if __name__ == "__main__":
    sys.exit(main())
