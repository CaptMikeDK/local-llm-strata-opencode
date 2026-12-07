# How to install this stack (Strata + OpenCode, fully local)

Tested on: Windows 11, NVIDIA RTX 3080 12 GB, Strata 0.1.75.x, OpenCode 2.4.5.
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
| Disk | ~15 GB free for model + engine (NVMe strongly recommended) | Kingston NVMe, ~10 GB model pack |
| Software | Windows / Linux, Node.js (for OpenCode) | — |

The model (Qwen4-35B-A3B UD-Q4_K_XL, a 35B Mixture-of-Experts with 3B active
parameters) needs ~10 GB in VRAM at Q4_K_XL with int8 KV cache. On an 8 GB card,
pick a smaller quant or a smaller model from the Strata model list.

## 1. Install Strata

Two options — the desktop app (GUI) or the terminal distribution (CLI). Both end
up running the same local inference engine.

**Desktop app:** install Strata, pick the model in the UI, press launch.

**Terminal distribution:**

```powershell
Expand-Archive strata-terminal-0.1.75.0-windows-x86_64.zip .
cd strata-terminal-0.1.75.0-windows-x86_64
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

```powershell
npm install -g @opencode/cli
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
- **Model loads slowly** — it should come from NVMe; at ~6 GB/s a 10 GB pack
  takes seconds, not minutes.
- **`strata bench` fails with telemetry auth** — use the bundled
  `scripts/strata_bench.py` instead; it talks to the local API directly.