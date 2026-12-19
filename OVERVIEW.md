# Local LLM stack: Strata + OpenCode on one RTX 3080 12 GB

A fully local AI coding stack: [Strata](https://github.com/strata-local) serving
**Qwen4-35B-A3B** (a 35B-parameter Mixture-of-Experts model with only 3B active
per token) on a single **RTX 3080 12 GB**, with **OpenCode** as the agent client.
No cloud APIs, no data leaving the machine — the inference server binds to
loopback only.

![Benchmark dashboard](assets/strata-speed-test.png)

## Headline numbers (measured Dec 7, 2026)

| | |
|---|---|
| Generation (decode) | **121.8 tok/s** avg (peak 128.1) |
| Prompt processing (prefill) | up to **3,606 tok/s** |
| Time to first token | **0.47 s** on a short prompt |
| Speculative acceptance (MTP) | **72%** of draft tokens |
| Model in VRAM | 9.7 / 12 GB — with a **131K-token context** |
| Disk reads | ~6 GB/s NVMe → the ~10 GB resident slice loads in **~2 s** |

## ⚡ Easy install — any NVIDIA GPU, three commands

**Free in the literal sense:** no subscription, no cloud API, no account, no
API keys — the model runs on your own hardware and the only ongoing cost is
electricity (single-digit dollars a month at typical use; see
[COST-COMPARE.md](COST-COMPARE.md)).

Works on **any NVIDIA GPU** — `setup_gpu.py` reads your card with `nvidia-smi`
and hands you the exact model pack + engine flags for it:

| Your VRAM | Examples | What runs | Expected speed |
|---|---|---|---|
| **12 GB+** | 3080, 3060 12, 4070, 5070 | Qwen4-35B-A3B Q4_K_XL — the pack this repo benchmarks | 3080: **121.8 tok/s** ✅ measured |
| **8 GB** | 3060 8, 3060 Ti, 3050 8, 4060 | smaller quant / MoE experts spill to system RAM | ~15–45 tok/s 🔶 est. |
| **<8 GB** | 3050 6 GB, older cards | 7–9B dense Q4 | — |

```powershell
python scripts/setup_gpu.py     # 0. detect YOUR card -> right model + flags
npm install -g @opencode/cli   # 1. the agent client
strata launch                  # 2. guided: pick the model → tune → serve
strata connect opencode        # 3. wire OpenCode to the local engine
```

Exact profiles ship for the **3080 12 GB** (measured), **3060 12 GB**, **3060 Ti
8 GB**, **3060 8 GB**, and **3050 8 GB**; any other NVIDIA card falls back to a
VRAM-tier recommendation. Add `--launch` to jump straight into Strata's guided
flow.

Open OpenCode in any project, pick the `strata` model. Done — no cloud account,
no API keys to manage, nothing leaves the machine.

The long way round, with manual configuration and troubleshooting:
**[HOWTO.md](HOWTO.md)**

## What was tested

- **[README.md](README.md)** — the full test summary: hardware inventory,
  LLM benchmark (decode / prefill / TTFT / speculative decoding / concurrency),
  NVMe disk speeds, and the cleanup that preceded it.
- **[COST-COMPARE.md](COST-COMPARE.md)** — Claude API & subscription pricing vs.
  local running cost: energy math with Norwegian, US, and UK power prices,
  break-even on the GPU, and an honest quality comparison.
- **Charts** — committed straight into `assets/`, so the repo carries **no
  dashboard backend and no external runtime dependency**. Every chart is
  reproducible from source: `scripts/extra_charts.py` regenerates the charts
  below with matplotlib, and `scripts/chart.py` renders `strata-speed-test.png`
  from `results/results.json`. The numbers behind them live in
  [COST-COMPARE.md](COST-COMPARE.md) and [README.md](README.md), and
  `scripts/check_consistency.py` (run in CI) fails the build when those
  documented figures drift from the benchmark data:
  - `monthly-vs-claude.png` — electricity by usage hours vs Claude Pro $20/mo
  - `gpu-tiers-decode.png` — decode throughput across GPU tiers

## Hardware

| Component | Detail |
|---|---|
| GPU | NVIDIA GeForce RTX 3080, 12 GB (driver 621.47) |
| CPU | AMD Ryzen 7 9700X — 8 cores / 16 threads |
| RAM | 64 GB DDR5-6000 |
| Storage | all-NVMe (Kingston): 1 TB OS drive, 2 TB model drive |

## Stack

> **Current as of December 19, 2026:** Strata 0.2.34 / engine 0.1.84 (native
> `strata` engine), Qwen4-35B-A3B **Balanced .strata tier**, MTP drafter —
> decode 117–136 tok/s depending on context. DFlash2 was tested and rejected
> on this 12 GB card (15–25% slower). Full details: README.md, section
> "Stack update — December 16–19, 2026". The table below documents the
> original December 7 setup.

| Layer | What |
|---|---|
| Engine | Strata 0.1.75.1 (`strata-q4-lite`), CUDA 13.0 |
| Model | Qwen4-35B-A3B UD-Q4_K_XL — MoE, 35B total / 3B active |
| Context | 131,072 tokens, KV cache int8, 16K tokens KV-resident |
| Speculative decoding | built-in MTP draft head, `--spec 3` (~72% draft acceptance) |
| Client | OpenCode v2.4.5, model `strata/qwen4-35b-a3b-ud-q4_k_xl` |

Engine flags of note:

```text
--pack qwen4-35b-a3b-ud-q4_k_xl   --prefill 4096        --kv int8
--max-context 131072              --kv-resident 16384   --expert-cache auto
--vision                          --mtp mtp-rt          --spec 3 --spec-min-p 0.5
--vram-reserve-mib 2048           --conversation-cache-mib 11008
```

## Why it is fast on a 12 GB card

- **MoE with 3B active parameters** — only a fraction of the 35B weights is
  touched per token, so the whole model plus a 131K context fits in 12 GB with
  room to spare.
- **MTP speculative decoding** — the engine drafts tokens with a built-in
  multi-token-prediction head and verifies them in parallel; ~72% acceptance
  multiplies decode throughput.
- **int8 KV cache** with 16K tokens kept resident — long contexts stay cheap
  in VRAM.
- **Everything on NVMe** — the model loads fast and stays resident (~9.9 GB in
  VRAM), so there is no disk traffic during generation.

![VRAM budget on the RTX 3080](assets/vram-budget.png)

## Reproducing the benchmark

```bash
python scripts/strata_bench.py                      # warmup + decode ×3 + prefill ×4 + concurrency ×4
uv run --with matplotlib python scripts/chart.py    # renders the dashboard PNG
uv run --with matplotlib --with numpy python scripts/extra_charts.py  # latency, VRAM, disk, GPU-tier, US/UK-subscription charts
python scripts/disk_bench.py C: F:                  # unbuffered NVMe test (drives as args)
```

`scripts/strata_bench.py` reads the API key from the local Strata runtime config
at run time and never prints or stores it. One caveat worth knowing: the engine's
conversation cache returns cached results for byte-identical prompts, so the
script tags every prompt with a unique run ID — otherwise prefill numbers
collapse to cache hits.

Raw numbers from the run: [`results/results.json`](results/results.json).

## Notes

- The inference API is **loopback-only** (`127.0.0.1`); nothing is exposed to
  the network.
- OpenCode talks to the engine through a local provider; memory search runs
  fully locally via ONNX embeddings (no cloud embeddings).

## License

MIT — see [LICENSE](LICENSE).