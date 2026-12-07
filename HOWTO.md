# How to install this stack (Strata + OpenCode, fully local)

Tested on: Windows 11, NVIDIA RTX 3080 12 GB, Strata 0.2.28 (Control 0.1.75.x), OpenCode 2.4.5.
Everything runs on your machine — the inference server binds to `127.0.0.1` only.

## ⚡ Easy mode — three commands

If Strata is installed and you have an NVIDIA GPU with 8 GB+ VRAM:

```powershell
npm install -g @opencode/cli   # 1. install the agent client
strata launch                  # 2. guided flow: pick model → tune → serve
strata connect opencode        # 3. wire OpenCode to the local engine
```

Then open OpenCode in any project and select the `strata` model. That's the
whole setup. Everything below is the long way round — for when you want to
understand each piece, configure by hand, or hit a problem.

## What you need

| Requirement | Minimum | What we run |
|---|---|---|
| GPU | NVIDIA, 8 GB+ VRAM (12 GB+ comfortable) | RTX 3080 12 GB |
| RAM | 16 GB (32 GB+ comfortable) | 64 GB |
| Disk | ~40 GB free for the 35B pack (smaller models: 5–20 GB); NVMe strongly recommended | Kingston NVMe, 34 GiB pack |
| Software | Windows / Linux, Node.js (for OpenCode) | — |

The model (Qwen4-35B-A3B UD-Q4_K_XL, a 35B Mixture-of-Experts with 3B active
parameters) needs ~10 GB in VRAM at Q4_K_XL with int8 KV cache. On an 8 GB card,
pick a smaller quant or a smaller model from the Strata model list.

## Picking the right model for your GPU

Two numbers decide what runs well: **VRAM** (what fits) and **memory
bandwidth** (how fast tokens come out). Disk speed only affects the first
load.

### The VRAM budget

```text
weights  +  KV cache  +  ~1–2 GB overhead  ≤  your VRAM
```

Weights scale with parameter count × quantization. Rough GGUF sizes:

| Quant | GB per billion params | Quality |
|---|---|---|
| Q8_0 | ~1.1 | near-lossless |
| Q6_K | ~0.85 | excellent |
| Q5_K_M | ~0.7 | very good |
| Q4_K_M / Q4_K_XL | ~0.6 | good — the sweet spot |
| Q3 and below | ~0.5 | noticeably worse |

The KV cache (conversation memory) adds ~0.5–2 GB depending on context
length; `--kv int8` halves it versus fp16.

### Dense vs. MoE — read this first

A **dense** model uses every parameter for every token: quality scales with
size, and so do VRAM and compute. A **Mixture-of-Experts (MoE)** model routes
each token to a small subset of "experts": **total parameters decide VRAM,
active parameters decide speed.**

This repo's model is the example: Qwen4-35B-A3B has 35B total parameters but
only **3B active per token** — 35B-class quality at close to 8B-class speed.
Strata keeps cold experts in system RAM (expert cache), so only ~10 GB needs
to stay resident in VRAM even though the pack is 34 GiB.

### What fits where (Q4-class quants)

| VRAM | Comfortable | Tight / with tricks |
|---|---|---|
| 8 GB | 7–9B dense Q4 | small MoE with expert spill to RAM |
| 12 GB | 12–14B dense Q4/Q5 | 30–35B MoE Q4 (~10 GB resident — this setup) |
| 16 GB | 14B Q6/Q8, 24B-class MoE | 32B dense Q3 |
| 24 GB | 32B dense Q4/Q5 | 70B Q2 with heavy offload |
| 32 GB+ | 70B Q4 | — |

Rules of thumb:

- If it doesn't fit, drop the quant first (Q4→Q3), then context length, then
  model size. Q8→Q4 costs little quality; Q4→Q3 costs real quality.
- Long contexts eat VRAM. Use `--kv int8` and cap `--kv-resident` (this
  setup: 16384 tokens resident, 131K max context).
- Check your VRAM with `nvidia-smi`, or Strata's monitor panel while running.

### Getting models into Strata

Strata has a built-in downloader — no Hugging Face account needed:

- **In the app:** Models page → pick a model → it downloads with resume,
  per-file progress, and pinned checksums. The source (Hugging Face or
  ModelScope, whichever is faster for you) is chosen automatically; in the
  terminal, `strata setup --set-source` overrides it.
- **Already have GGUF files?** Strata adopts existing model files — it scans
  the folder, tells you what's missing and where it would go, and uses your
  files under any name.
- **Terminal:** `strata launch` shows the pack size before it downloads, so
  you can back out if the disk isn't there.

For the 35B MoE in this repo, expect a ~34 GiB download. Smaller models
(7–14B) are 5–10 GB and a sensible starting point on 8–12 GB cards.

## 1. Install Strata

Official site: **www.stratat.com/en/download** · source & releases:
**github.com/Niko1221/Strata**. Free, no account required. Pick the download
that matches your GPU:

| System | Download |
|---|---|
| Windows · NVIDIA | Installer for **CUDA 13** (newer drivers) or **CUDA 12** (older) — the site lists both |
| Windows · AMD | HIP installer (per GPU generation) |
| Windows · other/CPU | plain x64 setup |
| Linux / macOS | `git clone https://github.com/Niko1221/Strata.git ~/Strata && cd ~/Strata && ./setup.sh` |

Run the installer — it fetches the app plus the engine that matches your
hardware, then you pick a model from the picker and press launch. That's the
desktop path; the model download happens in-app (see
[Getting models into Strata](#getting-models-into-strata)).

**Terminal distribution** (for the `strata` CLI used below): shipped with the
same release — unzip and put `bin` on PATH:

```powershell
Expand-Archive strata-terminal-<version>-windows-x86_64.zip .
cd strata-terminal-<version>-windows-x86_64
setx PATH "%PATH%;%CD%\bin"     # put `strata` on PATH (new shell needed)
```

Strata bundles its own Python — you do not need Python, Node, or a compiler
installed for Strata itself.

## 2. Launch the model

```powershell
strata launch
```

The guided flow lets you:
1. **Choose a model** — pick `qwen4-35b-a3b-ud-q4_k_xl` (downloads the pack;
   `strata launch` tells you the size first).
2. **Tune it** — context length, KV cache quantization, prefill batch,
   speculative decoding. The config used for this benchmark:

   ```text
   --max-context 131072   --kv int8   --kv-resident 16384
   --prefill 4096         --expert-cache auto
   --spec 3 --spec-min-p 0.5          # MTP speculative decoding
   --vram-reserve-mib 2048            --vision
   ```

3. **Serve** — Strata starts the engine and prints an OpenAI-compatible
   endpoint on loopback (e.g. `http://127.0.0.1:<port>/v1`).

Useful commands:

```powershell
strata doctor        # read-only component inventory
strata status        # telemetry snapshot
strata monitor       # terminal monitor
strata runtime start # run a profile as a managed background instance
```

## 3. Install OpenCode

OpenCode is the agent client you'll drive the model with (terminal UI and
desktop app). It needs Node.js — any recent LTS (`node -v` to check, from
nodejs.org). Then:

```powershell
npm install -g @opencode/cli
opencode --version    # tested with 2.4.5
```

## 4. Connect OpenCode to Strata

Easiest path — let Strata wire it up:

```powershell
strata connect opencode
```

Or configure it by hand in `~/.config/opencode/opencode.json`:

```jsonc
{
  "model": "strata/qwen4-35b-a3b-ud-q4_k_xl",
  "providers": {
    "strata": {
      "package": "@opencode/ai/providers/openai-compatible",
      "name": "Strata (local)",
      "settings": {
        "baseURL": "http://127.0.0.1:<port>/v1",   // port from `strata status`
        "apiKey": "strata-local",                  // loopback placeholder
        "headerTimeout": 600000,
        "chunkTimeout": 600000
      },
      "models": {
        "qwen4-35b-a3b-ud-q4_k_xl": {
          "name": "Qwen4-35B-A3B UD-Q4_K_XL (Strata local, 128K)",
          "type": "chat",
          "capabilities": {
            "tools": true,
            "input": ["text", "image"],
            "output": ["text"],
            "reasoning": { "supported": true, "toggle": true }
          },
          "limit": { "context": 131072, "input": 122880, "output": 8192 }
        }
      }
    }
  }
}
```

Start OpenCode in any project and select the `strata` model. That's it — no
cloud account, no API key to manage, nothing leaves the machine.

## 5. (Optional) Reproduce the benchmark

```powershell
python scripts/strata_bench.py                      # decode x3, prefill x4, concurrency x4
uv run --with matplotlib python scripts/chart.py    # renders the dashboard PNG
python scripts/disk_bench.py                        # unbuffered NVMe read/write test
```

`strata_bench.py` reads the API key from the local Strata runtime config at run
time and never prints or stores it. Note: the engine's conversation cache
returns cached results for byte-identical prompts, so the script tags every
prompt with a unique run ID.

## Troubleshooting

- **Engine won't start / OOM** — close GPU-heavy apps; check
  `[math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 1)`
  for free RAM, and lower `--max-context` or `--kv-resident`.
- **Model loads slowly** — it should come from NVMe; at ~6 GB/s the ~10 GB
  resident slice takes seconds, not minutes.
- **`strata bench` fails with telemetry auth** — use the bundled
  `scripts/strata_bench.py` instead; it talks to the local API directly.