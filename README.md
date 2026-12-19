# Full test results — December 7, 2026

Everything measured on one machine, one afternoon: LLM inference benchmarks,
NVMe disk speeds, and the hardware inventory behind them.

## Hardware

| Component | Detail |
|---|---|
| CPU | AMD Ryzen 7 9700X — 8 cores / 16 threads, 3.8 GHz base, 8 MB L2 + 32 MB L3 |
| RAM | 64 GB DDR5-6000 (2 × 32 GB) |
| GPU | NVIDIA RTX 3080 — 12 GB, driver 621.47, compute capability 8.6 |
| Motherboard | ASRock B850 LiveMixer WiFi (BIOS 4.60, 2026-09-17) |
| OS | Windows 11 Pro for Workstations (Insider build 26320) |
| Storage | C: Kingston 1 TB NVMe (OS) · F: Kingston 2 TB NVMe (models) |

## Stack

| Layer | What |
|---|---|
| Engine | Strata 0.1.75.1 (`strata-q4-lite`), CUDA 13.0 |
| Model | Qwen4-35B-A3B UD-Q4_K_XL — MoE, 35B total / 3B active params |
| Context | 131,072 tokens, KV cache int8, 16K tokens KV-resident |
| Speculative decoding | built-in MTP draft head, `--spec 3 --spec-min-p 0.5` |
| Client | OpenCode v2.4.5, model `strata/qwen4-35b-a3b-ud-q4_k_xl` |
| Network | inference API binds to `127.0.0.1` only — nothing leaves the machine |

Engine flags:

```text
--pack qwen4-35b-a3b-ud-q4_k_xl   --prefill 4096        --kv int8
--max-context 131072              --kv-resident 16384   --expert-cache auto
--vision                          --mtp mtp-rt          --spec 3 --spec-min-p 0.5
--vram-reserve-mib 2048           --conversation-cache-mib 11008
```

> **Updated December 19, 2026:** the machine now runs Strata 0.2.34 / engine
> 0.1.84 with the Qwen4-35B-A3B **Balanced .strata tier** and the MTP drafter —
> see [Stack update — December 16–19, 2026](#stack-update--december-16-19-2026)
> below. The tables above document the December 7–9 stack and are kept as history.

## LLM benchmark

Method: streaming requests against the live engine's OpenAI-compatible API.
Decode speed and prefill speed are engine-reported; time-to-first-token (TTFT)
is measured client-side as the first streamed delta (the model streams
reasoning tokens before content, and both count). Every prompt carries a unique
run ID because the engine's conversation cache would otherwise return cached
results for byte-identical prompts.

### Generation (decode) — 3 runs, 512 tokens each

| Run | tok/s |
|---|---|
| 1 | 119.1 |
| 2 | 118.2 |
| 3 | 128.1 |
| **Average** | **121.8** |

### Prompt processing (prefill) — 4 prompt sizes

| Prompt tokens | Prefill tok/s | TTFT |
|---|---|---|
| 482 | 1,086 | 0.47 s |
| 1,729 | 2,439 | 0.73 s |
| 3,445 | 3,316 | 1.06 s |
| 6,909 | **3,606** | 1.95 s |

### Speculative decoding (MTP, spec=3)

Draft-token acceptance rate: 74% / 72% / 70% — **avg 72%**. Roughly three
draft tokens are verified per step and ~2.2 land, which is what lifts decode
throughput above the non-speculative baseline.

### Concurrency — 4 parallel requests

Each request held **114–124 tok/s**; the engine interleaves streams, giving
~90 tok/s aggregate throughput per stream slot with 5.7 s wall time for the
batch. For a single interactive user this means background agents don't slow
your main conversation to a crawl.

![Where request time goes](assets/latency-anatomy.png)

### Resource usage

- VRAM: **9.7 / 12.0 GB** resident (model + int8 KV + vision tower)
- GPU utilization: **98%** during the bench
- System power draw under load: ~450 W at the wall

![VRAM budget](assets/vram-budget.png)

## Repeat benchmark pass — December 8–9, 2026

Seven runs of `scripts/strata_bench.py` on the same engine across two days, to
measure run-to-run variance rather than chase a single best number. Runs 1–5 were
executed on December 8; runs 6–7 on December 9.

> **Model caveat:** the engine served `qwen4-35b-a3b-gsq-rco-iq3_xxs` for all seven
> runs — it ignores the model name in the request payload and uses whatever is
> loaded. These figures are therefore for the GSQ-RCO-IQ3_XXS build, **not** the
> `ud-q4_k_xl` pack documented above, so they are not directly comparable to the
> December 7 numbers.

### Versus the December 7 baseline (UD-Q4_K_XL)

The two passes ran different quantizations, so this is a **build comparison, not a
repeat measurement**. Only rows this repo can independently support are listed —
claims that could not be verified against the archived runs or the engine are
omitted rather than repeated.

| Metric | UD-Q4_K_XL (Dec 7) | GSQ-RCO-IQ3_XXS (Dec 8–9) | Δ |
|---|---|---|---|
| Decode (average) | 121.8 tok/s | **171.4 tok/s** | **+40.7%** |
| Prefill (top tier, ~6.7K) | 3,606 tok/s | **3,903 tok/s** | **+8.2%** |
| Speculative acceptance | 72.0% | 67.8% | **−4.2 pp** |
| VRAM resident | 9.7 GB | 9.80–11.70 GB | bimodal |

**Read the +40.7% with three caveats:**

- **Asymmetric sampling.** The baseline is a single pass (3 samples × 512 tokens);
  the comparison is 7 runs (21 samples × 256 tokens). A 7-run mean is being compared
  against one pass, not against another mean.
- **Sample length differs.** December 7 generated 512 tokens per sample, December 8–9
  generated 256. Shorter generations carry proportionally more ramp-up, which biases
  the newer figure *down* — so +40.7% is conservative on this axis, not inflated.
- **"Peak" means two different things.** 171.4 is the mean of run-averages; the
  highest *single* decode sample across all 21 was **184.1** (run 3). The prefill
  3,903 is a mean of top-tier measurements whose single-run peak was 3,922.

Lower speculative acceptance alongside higher decode is consistent with the faster
build accepting proportionally more of fewer drafts — throughput rose while the
acceptance ratio fell.

VRAM headroom in the high cache state is **587 MiB** (11,701 of 12,288 MiB). The
model fits in 12 GB, but tightly.

### Generation (decode) — 7 runs × 3 samples of 256 tokens

| Run | Date | Samples (tok/s) | Run avg | Spec accept |
|---|---|---|---|---|
| 1 | Dec 8 | 180.7 / 169.1 / 164.7 | 171.5 | 64.4% |
| 2 | Dec 8 | 163.9 / 173.3 / 158.7 | 165.3 | 66.0% |
| 3 | Dec 8 | 184.1 / 172.6 / 164.3 | 173.7 | 69.2% |
| 4 | Dec 8 | 164.2 / 162.8 / 179.4 | 168.8 | 68.8% |
| 5 | Dec 8 | 178.7 / 169.4 / 171.4 | 173.2 | 67.1% |
| 6 | Dec 9 | 165.6 / 177.0 / 171.9 | 171.5 | 66.8% |
| 7 | Dec 9 | 183.9 / 166.1 / 176.9 | 175.6 | 72.6% |
| **Mean** | — | 21 samples | **171.4** | **67.8%** |

Spread across the seven run-means: **±3.2 tok/s (1.8%)** — normal thermal and
scheduler noise, not a regression. Run 7 posted the highest decode average and the
highest spec acceptance of the set; run 2 the lowest. There is no drift across the
December 8 → 9 boundary: runs 6 and 7 (171.5 / 175.6) sit inside the band set by
the first five.

### Prompt processing (prefill)

| Prompt tokens | Run 1 | Run 2 | Run 3 | Run 4 | Run 5 | Run 6 | Run 7 | Mean |
|---|---|---|---|---|---|---|---|---|
| ~470 | 1,636 | 1,540 | 1,521 | 1,762 | 1,760 | 1,583 | 1,269 | 1,582 |
| ~1,700 | 3,122 | 2,893 | 2,983 | 2,989 | 2,931 | 2,939 | 2,739 | 2,942 |
| ~3,350 | 3,693 | 3,605 | 3,662 | 3,604 | 3,761 | 3,712 | 3,726 | 3,680 |
| ~6,750 | 3,922 | 3,892 | 3,912 | 3,892 | 3,894 | 3,911 | 3,897 | **3,903** |

TTFT at ~6.7K tokens ranged 1.73–1.80 s → **1.77 s** mean. Prefill at the top end
is the most repeatable metric measured here — **0.8% spread** (3,892–3,922 tok/s)
across all seven runs.

The small-prompt tiers are the noisiest part of the benchmark. Run 7 is a clear
outlier at both ends of the low tier (1,269 and 2,739 tok/s, well below the
1,521–1,762 and 2,893–3,122 bands set by the other six) — and it is the same run
that posted the best decode numbers. Decode and small-prompt prefill moved in
opposite directions there, so treat single-run low-tier figures as unreliable and
read the mean instead.

### Concurrency — 4 parallel requests × 128 tokens

| Run | Aggregate tok/s | Wall | Per-request tok/s |
|---|---|---|---|
| 1 | 136.9 | 3.74 s | 181.6 / 175.6 / 170.1 / 171.6 |
| 2 | 123.3 | 4.15 s | 152.1 / 161.9 / 178.4 / 152.1 |
| 3 | 129.2 | 3.96 s | 164.9 / 168.0 / 174.4 / 163.3 |
| 4 | 138.7 | 3.69 s | 163.3 / 180.3 / 192.5 / 190.2 |
| 5 | 135.0 | 3.79 s | 161.4 / 169.4 / 182.1 / 184.1 |
| 6 | 137.5 | 3.72 s | 179.4 / 190.3 / 169.2 / 168.5 |
| 7 | 128.5 | 3.98 s | 158.9 / 173.4 / 168.5 / 173.7 |
| **Mean** | **132.7** | **3.86 s** | — |

Per-stream TTFT under contention ranged 0.24–3.32 s across all 28 requests: the
queueing delay lands in time-to-first-token, while steady-state decode per stream
stays near 152–193 tok/s.

### Resource usage

| | Run 1 | Run 2 | Run 3 | Run 4 | Run 5 | Run 6 | Run 7 |
|---|---|---|---|---|---|---|---|
| VRAM before | 11,373 | 9,816 | 9,828 | 11,558 | 11,584 | 11,701 | 9,797 |
| VRAM after | 11,292 | 9,782 | 9,721 | 11,574 | 11,541 | 11,552 | 9,738 |
| GPU util under load | 98% | 99% | 99% | 99% | 99% | 99% | 99% |

(MiB.) VRAM is **bimodal**, and it splits the same way on both days: runs 1, 4, 5
and 6 sit at ~11.4–11.7 GB, runs 2, 3 and 7 at ~9.8 GB. The difference is cache
state, not the model — the high runs executed while this OpenCode session held a
long resident context, the low runs started colder. **If you are chasing
reproducibility, pin the cache state first**: it moved 1.9 GB between runs while
decode moved under 2%. Note that the ~9.8 GB state is the minority case here (3 of
7 runs), so the ~11.5 GB figure is the more representative resident footprint.

### Raw data

[`results/run-2.json`](results/run-2.json) · [`results/run-3.json`](results/run-3.json) ·
[`results/run-4.json`](results/run-4.json) · [`results/run-5.json`](results/run-5.json) ·
[`results/run-6.json`](results/run-6.json) · [`results/run-7.json`](results/run-7.json)

Run 1's JSON was overwritten by the second run before archiving — its figures above
come from the captured console output. Every other table cell in this section was
verified programmatically against the archived JSON files.

## Stack update — December 16–19, 2026

The stack moved to the current Strata release line: **app 0.2.34, Control
0.1.84, engine 0.1.84** (native `strata` engine), serving the **Qwen4-35B-A3B
Balanced .strata tier** — not the q4-lite / UD-Q4_K_XL path documented above.
MTP drafter, int8 KV, vision enabled, max-context 131,072.

### Decode (MTP, engine-reported)

| Context | Engine | tok/s |
|---|---|---|
| ~33K | 0.1.81 | 130.8 / 135.6 |
| ~62K | 0.1.84 | 117.2 / 123.5 |
| ~75K | 0.1.81 | 125.2 |

Decode slows gently as context grows, as expected. Prefill on a cached long
context runs at 424–475 tok/s because the conversation cache reuses >99.9% of
the prompt (24–122 tokens read fresh per turn).

### DFlash2 drafter — tested twice, rejected

Strata 0.2.34 claims DFlash2 is 6–17% faster than MTP on Ampere (their
measurements: RTX 3090 / 3090 Ti, RTX 4060 Ti, RTX 4070). On this **RTX 3080
12 GB** it measured **15–25% slower** on both engine generations tested:

| Engine | MTP | DFlash2 |
|---|---|---|
| 0.1.83 | 130.8 / 135.6 tok/s | 99–123 tok/s |
| 0.1.84 | 117.2 / 123.5 tok/s | 99–117 tok/s |

The engine logs its own warning at startup: *"on a 12 GB NVIDIA card the MTP
drafter was faster in most measurements."* Likely cause: the DFlash2 drafter
takes 356 MiB of VRAM that comes straight out of the expert cache, and on a
12 GB card expert misses stream over PCIe anyway, so the trade goes negative.
The release's Ampere gains were measured on 24 GB cards, where the drafter
does not squeeze the cache. The DFlash2 pack (213 MB) was deleted after
testing. **MTP remains the drafter of record for this machine.**

### Cold-start anatomy (engine log, 0.1.81)

Time from engine start to "session is up" ≈ **45–60 s**: embeddings + native
matrices + head ~4 s, profile pre-fill 7.9 s, **page-locked expert tier
(17.96 GiB pinned to RAM) 27.9 s**. Disk is not the bottleneck — model files
map from the OS page cache and read at 2.4 GB/s, so a "cached" reload costs
the same ~1 minute as a cold one. `STRATA_Q4S_PCIE_TIER=0` skips the 28 s
pinning at the cost of slower expert misses during generation (untested here).

### RAM bandwidth (DDR5-6000, 2 × 32 GB, tuned timings)

Single-thread copy 23.2 GB/s · 16-thread copy aggregate 29.9 GB/s · read
aggregate 61.6 GB/s (theoretical dual-channel 96 GB/s).

### Not applicable to this card

- `STRATA_RTX30_Q4_EXACT` (bit-exact RTX 30 kernels, 0.2.33+) is only enabled
  by Control on 20 GB+ cards (3090 / 3090 Ti / A5000 / A6000). The 3080 12 GB
  is in the "no change" group — verified: the flag is absent from the run
  config's env.

Raw A/B data: [`results/dec16-19-drafter-ab.json`](results/dec16-19-drafter-ab.json)

## Electricity cost per million tokens

Both builds were measured at the **same ~450 W wall draw** under load (RTX 3080
320 W TGP + system), so the energy per token differs only because the GSQ build
finishes the same work in fewer seconds. Methodology, sourced electricity prices
and FX rates live in [COST-COMPARE.md](COST-COMPARE.md); the figures below are
derived from them, not independently sourced.

| Build | Decode | Tokens/hour | Energy per 1M output tokens |
|---|---|---|---|
| UD-Q4_K_XL (Dec 7) | 121.8 tok/s | 0.44 MTok/h | **1.03 kWh** |
| GSQ-RCO-IQ3_XXS (Dec 8–9) | 171.4 tok/s | 0.62 MTok/h | **0.73 kWh** |

At $0.30/kWh that is **$0.31 → $0.22 per MTok**, a **29% reduction**. Fully
amortized over a $600 GPU across 4 years at 6 h/day: **$0.46 → $0.33 per MTok**.

Cost per 1M output tokens by region, at the sourced rates in COST-COMPARE.md:

| Region | Rate | UD-Q4_K_XL | GSQ-RCO-IQ3_XXS |
|---|---|---|---|
| 🇳🇴 NO1 Oslo, Dec 2026 | 3.50 NOK/kWh (~$0.35) | ~$0.36 | **~$0.26** |
| 🇳🇴 NO1 Oslo, 2026 avg | 2.11 NOK/kWh (~$0.21) | ~$0.22 | **~$0.15** |
| 🇳🇴 NO4 Tromsø, Dec 2026 | 0.71 NOK/kWh (~$0.07) | ~$0.07 | **~$0.05** |
| 🇺🇸 US national avg | $0.18/kWh | ~$0.19 | **~$0.13** |
| 🇬🇧 UK Ofgem cap | ~$0.34/kWh | ~$0.35 | **~$0.25** |

Two caveats worth keeping attached to these numbers:

- **This is marginal electricity only.** It excludes hardware amortization, cooling
  overhead beyond the measured wall draw, and idle draw between requests. The
  monthly-bill tables in COST-COMPARE.md track GPU-hours, so they are unchanged by
  the faster build — a quicker model costs the same per hour, it just yields more
  tokens inside that hour.
- **Norway is not uniformly cheap.** At the sourced 2026 Nord Pool rates, US
  national average ($0.18/kWh) is cheaper than every Norwegian price area listed
  here, because December NO1 spot runs ~3.50 NOK/kWh. The cheap-Norway case holds
  for NO4/Tromsø and for off-peak scheduling, not for Oslo in December.

## Live monitoring (Strata dashboard)

The Strata monitor during a real work session — idle between requests, after
a day of agent use:

![Strata live monitor](assets/strata-monitor.png)

| Reading | Value |
|---|---|
| Last request | 292 tokens @ 120.8 tok/s |
| Decode / prefill (live) | 120.8 / 3,169 tok/s — matches the benchmark |
| VRAM | 10.0 / 12 GB (KV$ cache loaded; experts 1.9 / 3.8 GB) |
| Context fill | 46% (60K / 131K tokens) · system RAM 4.5 / 64 GB |
| Power | 96 W of 350 W level · GPU fan 0% · GPU 1,710 MHz · CPU 45°C |
| Energy since engine start | **268.1 Wh** |
| SSD temperature | 33°C |

The recent-requests panel shows the conversation cache at work: prompts of
63K–95K tokens with 23K–95K tokens reused (VRAM hit rate 73–84%), so repeated
context costs almost nothing to reprocess.

## Disk benchmark

Method: custom `scripts/disk_bench.py` — unbuffered I/O via Win32
(`FILE_FLAG_NO_BUFFERING` / `FILE_FLAG_WRITE_THROUGH`), 1 GiB random-data test
files, deleted after each run. Bypasses the OS page cache, so numbers reflect
the actual NVMe media. (`winsat disk` was unusable — it requires elevation.)

| Drive | Seq write | Seq read | 4K random read |
|---|---|---|---|
| C: (Kingston 1 TB, OS) | 2,620.4 MiB/s | **5,928.9 MiB/s** | 70.6 MiB/s (18,063 IOPS) |
| F: (Kingston 2 TB, models) | 1,950.4 MiB/s | **5,795.1 MiB/s** | 60.9 MiB/s (15,590 IOPS) |

→ At ~6 GB/s sequential read, the ~10 GB resident slice loads into VRAM in
**~2 seconds**. Model switches are effectively instant.

![NVMe disk benchmark](assets/disk-bench.png)

## Cleanup performed before testing

- Removed 7 redundant AI tool installations + their caches: **17.6 GB reclaimed**
- C: free space after cleanup: 310 GB
- Kept only OpenCode + Strata as AI tooling; games and other software untouched on C:

## Reproduce it

```bash
python scripts/strata_bench.py                      # decode ×3, prefill ×4, concurrency ×4
uv run --with matplotlib python scripts/chart.py    # renders assets/strata-speed-test.png
python scripts/disk_bench.py C: F:                  # unbuffered NVMe test (drives as args)
```

`scripts/strata_bench.py` reads the API key from the local Strata runtime
config at run time and never prints or stores it.

Raw numbers from the run: [`results/results.json`](results/results.json).

> **Two UD-Q4_K_XL passes exist.** A later re-run recorded decode 124.5 tok/s,
> prefill 3,644 tok/s and 76% spec acceptance; it is archived as
> [`results/results-udq4-rerun.json`](results/results-udq4-rerun.json). The
> figures in this document, the charts and the cost model all use the
> December 7 pass above. The rerun is kept for run-to-run variance reference
> only and is not quoted elsewhere.

Overview, charts & quick install: [OVERVIEW.md](OVERVIEW.md) · Detailed install guide: [HOWTO.md](HOWTO.md) · Cost analysis: [COST-COMPARE.md](COST-COMPARE.md)