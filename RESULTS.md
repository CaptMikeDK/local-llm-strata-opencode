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
Install guide: [HOWTO.md](HOWTO.md) · Cost analysis: [COST-COMPARE.md](COST-COMPARE.md)