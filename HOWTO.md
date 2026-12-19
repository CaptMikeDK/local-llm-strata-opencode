# How to install this stack (Strata + OpenCode, fully local)

Tested on: Windows 11, NVIDIA RTX 3080 12 GB, Strata 0.2.28 (Control 0.1.75.x), OpenCode 2.4.5.
Everything runs on your machine — the inference server binds to `127.0.0.1` only.

## ⚡ Easy mode — three commands

**Free, literally:** no subscription, no cloud API, no account — everything
runs on your own hardware; the only ongoing cost is electricity (see
[COST-COMPARE.md](COST-COMPARE.md)).

If Strata is installed and you have **any NVIDIA GPU** (8 GB+ VRAM):

```powershell
python scripts/setup_gpu.py     # 0. detect YOUR card -> right model + flags
npm install -g @opencode/cli   # 1. install the agent client
strata launch                  # 2. guided flow: pick model → tune → serve
strata connect opencode        # 3. wire OpenCode to the local engine
```

`setup_gpu.py` works on any NVIDIA card — exact profiles for the 3080 12 GB,
3060 12 GB, 3060 Ti 8 GB, 3060 8 GB, and 3050 8 GB; every other card gets a
VRAM-tier recommendation (see "What fits where" below).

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

Two ways to do it: let Strata write the config for you, or add the provider
block by hand. Hand-adding is documented here because it's also what you need
to know to tune the setup later.

### Option A — automatic

```powershell
strata connect opencode
```

Strata writes the provider block into OpenCode's config for you. Done — skip
to [Selecting the model](#selecting-the-model).

### Option B — by hand

**Where the file lives.** OpenCode reads config from several places, merged
lowest → highest precedence:

| # | File | Scope |
|---|---|---|
| 1 | `~/.config/opencode/opencode.json` (Windows: `%USERPROFILE%\.config\opencode\`) | every project, this user |
| 2 | `opencode.json` in the project root (or any parent directory) | this project |
| 3 | `.opencode/opencode.json` in the project | this project, overrides #2 |
| 4 | `%ProgramData%\opencode` (Windows) / `/etc/opencode` (Linux) | machine-wide, overrides all |

For a local engine, the global file (#1) is the right home — the endpoint is
the same for every project. Both `.json` and `.jsonc` work; JSONC allows
comments and trailing commas. Add `"$schema": "https://opencode.ai/config.json"`
as the first key for editor autocomplete and validation. Config changes apply
live — OpenCode watches the file, no restart needed.

**The minimal working config** (global file, `~/.config/opencode/opencode.json`):

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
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

Field by field:

| Field | Why it's there |
|---|---|
| `"model"` | Default model, `provider/model` format — OpenCode starts on Strata instead of asking |
| `package` | The runtime that speaks OpenAI's chat-completions API — what Strata's engine exposes |
| `settings.baseURL` | The engine's loopback endpoint. The port comes from `strata status` (it can change between installs) |
| `settings.apiKey` | The engine doesn't check credentials on loopback; any placeholder string works |
| `headerTimeout` / `chunkTimeout` | Milliseconds. Defaults are 5 min (headers) / 15 min (chunks); 600000 = 10 min each, generous headroom for long prefills and deep-reasoning turns |
| `capabilities` | `tools: true` enables agent tool-calling; `input: ["text", "image"]` matches the model's vision tower; `reasoning.toggle` exposes the think/no-think switch |
| `limit` | Context window OpenCode may use for trimming: 131072 total, 122880 prompt, 8192 completion |

### The full production config (what this repo actually runs)

The minimal config works, but the real one adds three things: a
`compatibility` block so OpenCode parses the engine's reasoning stream
correctly, `body` defaults for sampling, and **variants** — named presets you
can switch between with one keystroke:

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "model": "strata/qwen4-35b-a3b-ud-q4_k_xl",
  "providers": {
    "strata": {
      "package": "@opencode/ai/providers/openai-compatible",
      "name": "Strata (local)",
      "settings": {
        "baseURL": "http://127.0.0.1:<port>/v1",
        "apiKey": "strata-local",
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
            "reasoning": {
              "supported": true,
              "toggle": true,
              "effort": ["none", "low", "medium", "high"],
              "budget": { "min": 0, "max": 8192 }
            }
          },
          "compatibility": {
            "reasoningField": "reasoning_content",
            "supportsThinkingBlockBinding": true,
            "supportsEffortUpdates": true,
            "supportsPromptCacheKey": true
          },
          "limit": { "context": 131072, "input": 122880, "output": 8192 },
          "body": {
            "reasoning_effort": "medium",
            "reasoning_budget_tokens": 2048,
            "temperature": 0.7,
            "top_p": 0.9,
            "top_k": 20,
            "min_p": 0.0
          },
          "variants": [
            { "id": "think",  "body": { "reasoning_effort": "high",   "reasoning_budget_tokens": 6144, "temperature": 1.0, "top_p": 0.95 } },
            { "id": "medium", "body": { "reasoning_effort": "medium", "reasoning_budget_tokens": 2048, "temperature": 0.7, "top_p": 0.9 } },
            { "id": "fast",   "body": { "reasoning_effort": "low",    "reasoning_budget_tokens": 1024, "temperature": 0.6, "top_p": 0.85 } },
            { "id": "plan",   "body": { "reasoning_effort": "high",   "reasoning_budget_tokens": 6144, "temperature": 0.5, "top_p": 0.95, "top_k": 20, "min_p": 0.0 } },
            { "id": "none",   "body": { "reasoning_effort": "none",   "temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5 } }
          ]
        }
      }
    }
  }
}
```

What the extra pieces do:

- **`compatibility.reasoningField: "reasoning_content"`** — the engine streams
  the model's chain-of-thought in a separate `reasoning_content` field (not
  `reasoning`). Without this, OpenCode shows reasoning as plain text or drops
  it. The three `supports*` flags turn on thinking-block binding, live effort
  changes, and prompt-cache key passthrough.
- **`body`** — JSON merged into *every* request: sampling defaults plus a
  medium reasoning budget (2048 tokens). The engine accepts these as
  OpenAI-compatible parameters.
- **`variants`** — named presets overriding `body` per mode:

  | Variant | Reasoning | Sampling | Use for |
  |---|---|---|---|
  | `think` | high, 6144-token budget | temp 1.0 | hard bugs, architecture |
  | `medium` | medium, 2048 | temp 0.7 | everyday coding (default) |
  | `fast` | low, 1024 | temp 0.6 | quick edits, renames, chat |
  | `plan` | high, 6144 | temp 0.5 | planning — deterministic and thorough |
  | `none` | off | temp 0.7, presence-penalty 1.5 | fastest replies, no thinking tokens |

You can also add more models under the same provider (a second Strata profile
on another port, a smaller fallback model, …) — each entry under `models`
becomes `strata/<model-id>`.

### Selecting the model

Start `opencode` in any project, then:

- `/models` → pick **Strata (local)** → pick the model (and a variant).
- Or set it once in config: `"model": "strata/qwen4-35b-a3b-ud-q4_k_xl"`.
- Variants can be selected per-session as `strata/qwen4-35b-a3b-ud-q4_k_xl#think`
  (agent and command model references support the `#variant` suffix).

Sanity check: ask it something and watch `strata monitor` — if tokens are
flowing there, the wiring is good. No cloud account, no API key to manage,
nothing leaves the machine.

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