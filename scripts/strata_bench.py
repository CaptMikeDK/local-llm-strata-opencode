"""Strata speed test: Qwen4-35B-A3B on RTX 3080 12 GB.

Phases:
  1. warmup (excluded from results)
  2. decode x3        - generation speed, 256 tokens each
  3. prefill x4       - prompt processing at ~0.5k / 2k / 4k / 8k tokens
  4. concurrency      - 4 parallel decode requests, aggregate throughput

The API key is read from the runtime config at run time and never printed.
Results are written to results.json next to this script.
"""

from __future__ import annotations

import http.client
import json
import subprocess
import threading
import time
import uuid
from pathlib import Path

RUN_ID = uuid.uuid4().hex[:8]  # keeps every prompt unique so the engine's conversation cache cannot skew results

HERE = Path(__file__).parent
INSTANCES_DIR = Path.home() / ".strata/data/native-instances"
HOST, PORT = "127.0.0.1", 18500
MODEL = "qwen4-35b-a3b-ud-q4_k_xl"

FILLER = (
    "The history of computing is a story of abstraction: each generation hides more machinery "
    "behind simpler interfaces. Transistors replaced vacuum tubes, integrated circuits replaced "
    "transistors, and compilers replaced machine code. "
)


def build_prompt(target_tokens: int) -> str:
    """Roughly target_tokens of English text (~4 chars per token)."""
    parts = []
    n = 0
    i = 0
    while n < target_tokens:
        seg = f"[{RUN_ID}-{i}] " + FILLER
        parts.append(seg)
        n += len(seg) // 4
        i += 1
    return "".join(parts)


def one_request(key: str, prompt: str, max_tokens: int, label: str) -> dict:
    """Send one streaming chat completion; return client + engine timings."""
    body = json.dumps(
        {
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "stream": True,
        }
    )
    conn = http.client.HTTPConnection(HOST, PORT, timeout=600)
    t0 = time.perf_counter()
    conn.request(
        "POST",
        "/v1/chat/completions",
        body,
        {
            "Content-Type": "application/json",
            "Authorization": "Bearer " + key,
        },
    )
    resp = conn.getresponse()
    if resp.status != 200:
        raise RuntimeError(f"{label}: HTTP {resp.status}")

    ttft = None
    last = None
    buf = b""
    while True:
        chunk = resp.read(1)
        if not chunk:
            break
        buf += chunk
        if buf.endswith(b"\n\n"):
            line = buf.decode("utf-8", "replace").strip()
            buf = b""
            if line.startswith("data: ") and line != "data: [DONE]":
                try:
                    obj = json.loads(line[6:])
                except json.JSONDecodeError:
                    continue
                delta = (obj.get("choices") or [{}])[0].get("delta") or {}
                # first token of any kind (thinking models stream reasoning_content first)
                if (delta.get("content") or delta.get("reasoning_content")) and ttft is None:
                    ttft = time.perf_counter() - t0
                last = obj
    t_end = time.perf_counter()
    conn.close()

    timings = (last or {}).get("timings") or {}
    usage = (last or {}).get("usage") or {}
    predicted = timings.get("predicted_n") or usage.get("completion_tokens") or 0
    prompt_n = timings.get("prompt_n") or usage.get("prompt_tokens") or 0
    draft = timings.get("draft_n") or 0
    accepted = timings.get("draft_n_accepted") or 0
    return {
        "label": label,
        "cache_n": timings.get("cache_n"),
        "prompt_tokens": prompt_n,
        "completion_tokens": predicted,
        "ttft_s": round(ttft, 3) if ttft is not None else None,
        "total_s": round(t_end - t0, 3),
        "engine_decode_tps": round(timings.get("predicted_per_second"), 1)
        if timings.get("predicted_per_second")
        else None,
        "engine_prefill_tps": round(timings.get("prompt_per_second"), 1) if timings.get("prompt_per_second") else None,
        "client_decode_tps": round(predicted / ((t_end - t0) - (ttft or 0)), 1)
        if ttft and predicted and (t_end - t0) - ttft > 0
        else None,
        "draft_n": draft,
        "draft_accepted": accepted,
        "spec_accept_rate": round(accepted / draft, 3) if draft else None,
        "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
    }


def gpu_snapshot() -> dict:
    try:
        out = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total,utilization.gpu,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            check=False,
            text=True,
            timeout=15,
        ).stdout.strip()
        name, used, total, util, drv = [x.strip() for x in out.split(",")]
        return {
            "gpu": name,
            "vram_used_mib": int(used),
            "vram_total_mib": int(total),
            "util_pct": int(util),
            "driver": drv,
        }
    except Exception as exc:
        return {"error": str(exc)}


def find_instance_config() -> Path:
    """Newest native-instance config (the instance id changes on reinstall)."""
    configs = sorted(INSTANCES_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not configs:
        raise FileNotFoundError(f"no Strata instance configs in {INSTANCES_DIR}")
    return configs[0]


def main() -> None:
    key = json.loads(find_instance_config().read_text())["api_key"]
    results: dict = {"gpu_after_load": gpu_snapshot(), "phases": {}}

    # health
    conn = http.client.HTTPConnection(HOST, PORT, timeout=15)
    conn.request("GET", "/health")
    health = json.loads(conn.getresponse().read())
    conn.close()
    results["health"] = health

    # 1. warmup (excluded)
    results["phases"]["warmup"] = one_request(key, "Say hello in one short sentence.", 32, "warmup")
    print("warmup done:", results["phases"]["warmup"]["engine_decode_tps"], "tok/s")

    # 2. decode x3
    decode_prompts = [
        (
            "Explain in detail how an NVMe SSD differs from a SATA SSD, covering the interface, "
            "latency, queue depth, and why file systems matter."
        ),
        (
            "Describe step by step how a compiler turns C source code into an optimized executable, "
            "including parsing, intermediate representation, and optimization passes."
        ),
        (
            "Write a detailed technical overview of how transformer attention works, covering query, "
            "key, and value projections and the softmax scaling."
        ),
    ]
    dec = []
    for i, p in enumerate(decode_prompts, 1):
        r = one_request(key, f"[{RUN_ID}] " + p, 256, f"decode-{i}")
        dec.append(r)
        print(
            f"decode-{i}: {r['engine_decode_tps']} tok/s (client {r['client_decode_tps']}), "
            f"spec accept {r['spec_accept_rate']}"
        )
    results["phases"]["decode"] = dec

    # 3. prefill x4
    pre = []
    for target in (500, 2000, 4000, 8000):
        r = one_request(key, build_prompt(target), 8, f"prefill-{target}")
        pre.append(r)
        print(
            f"prefill ~{target}: {r['prompt_tokens']} tok prompt, {r['engine_prefill_tps']} tok/s, TTFT {r['ttft_s']} s"
        )
    results["phases"]["prefill"] = pre

    # 4. concurrency: 4 parallel decode requests
    barrier = threading.Barrier(4)
    conc_results: list = [None] * 4

    def worker(idx: int) -> None:
        barrier.wait()
        conc_results[idx] = one_request(
            key, f"[{RUN_ID}] " + decode_prompts[idx % 3] + f" (variant {idx})", 128, f"conc-{idx + 1}"
        )

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    t0 = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall = time.perf_counter() - t0
    total_tok = sum(r["completion_tokens"] for r in conc_results)
    results["phases"]["concurrency"] = {
        "requests": conc_results,
        "wall_s": round(wall, 2),
        "aggregate_tps": round(total_tok / wall, 1),
        "per_request_tps": [r["engine_decode_tps"] for r in conc_results],
    }
    print(f"concurrency x4: aggregate {total_tok / wall:.1f} tok/s, wall {wall:.1f} s")

    results["gpu_after_bench"] = gpu_snapshot()
    out = HERE / "results.json"
    out.write_text(json.dumps(results, indent=2))
    print("saved:", out)


if __name__ == "__main__":
    main()
