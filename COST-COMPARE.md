# Claude vs. local: what it actually costs

Comparing **Claude (API + subscriptions)** against **running a local model on a
consumer GPU with 8 GB+ VRAM** — using the measured numbers from this machine
(RTX 3080 12 GB, Qwen4-35B-A3B via Strata). Two quantizations are carried
through the cost math: the December 7 **UD-Q4_K_XL** baseline and the faster
December 8–9 **GSQ-RCO-IQ3_XXS** build (7-run mean, see
[RESULTS.md](RESULTS.md)).

![Claude vs. local cost comparison](assets/cost-compare.png)

> Interpretation note: "8+ GPU" is read as *a single GPU with 8 GB+ VRAM*.
> A multi-GPU rig section is at the bottom.

## The measured local baseline

| Metric | UD-Q4_K_XL (Dec 7) | GSQ-RCO-IQ3_XXS (Dec 8–9) |
|---|---|---|
| Decode (generation) | **121.8 tok/s** avg | **171.4 tok/s** avg (7-run mean) |
| Prefill (prompt processing) | up to 3,606 tok/s | up to 3,903 tok/s |
| Power draw under load | ~450 W wall (RTX 3080 320 W TGP + system) | ~450 W wall — same rig, same load |
| Tokens per hour of continuous generation | 121.8 × 3600 ≈ **0.44 MTok/h** | 171.4 × 3600 ≈ **0.62 MTok/h** |
| Energy per 1M output tokens | **1.03 kWh** | **0.73 kWh** |

**Energy cost per million output tokens** (at $0.30/kWh):

```text
0.45 kW × $0.30/kWh = $0.135 per hour        (identical for both builds)

UD-Q4_K_XL:       $0.135 ÷ 0.44 MTok/h ≈ $0.31 per MTok
GSQ-RCO-IQ3_XXS:  $0.135 ÷ 0.62 MTok/h ≈ $0.22 per MTok
```

The GSQ build is **29% cheaper per token** on electricity. Not because it draws
less power — the rig still pulls ~450 W either way — but because it finishes the
same work in fewer seconds.

**Fully amortized** — adding a $600 GPU over 4 years at 6 h/day of use
($0.0685/h of hardware): **≈ $0.46 per MTok** with UD-Q4_K_XL, **≈ $0.33** with
GSQ-RCO-IQ3_XXS, all-in.

Prefill is negligible: 1M prompt tokens ≈ 4.6 min of GPU ≈ $0.01–0.02.

## Claude pricing (official, December 2026)

### API — per million tokens

| Model | Input | Output | vs. local (~$0.31–0.46) |
|---|---|---|---|
| Claude Fable 5.2 | $8 | $40 | ~100× more expensive |
| Claude Opus 5.5 | $4 | $20 | ~50× more expensive |
| Claude Sonnet 5.5 | $2 | $10 | ~25× more expensive |
| Claude Haiku 5.5 (≤100K) | $0.10 | $0.50 | ~1.5× — still competitive |

Batch API halves these; prompt-cache hits cost 0.05–0.1× input.

### Subscriptions (flat rate)

| Plan | Price | What you get |
|---|---|---|
| Pro | $20/mo ($17 annual) | Everyday work, Claude Code, limited usage |
| Max | $100/mo | 5× Pro usage + $100/mo API credits |
| Ultra | $200/mo | 10× Pro usage, no 5-hour limits |

## How many tokens do you actually get? (subscription limits)

**Anthropic does not publish a token cap for any subscription plan.** Officially
(Dec 2026), limits work like this:

| | Pro ($20) | Max ($100) | Ultra ($200) |
|---|---|---|---|
| 5-hour session limit | 1× | 5× Pro | **none** (verified accounts) |
| Weekly limit (all models) | 1× | 5× Pro | 10× Pro |
| Fable 5.2 access | usage credits only | up to 50% of weekly limit | up to 50% of weekly limit |
| Context window per conversation | up to 1M | up to 1M | up to 1M |
| Bonus monthly API credits | — | $100 | $200 |

Usage is metered dynamically: "how fast you reach a limit depends on the model
you use, how long your chats are, and how large your files are" (support docs).
All surfaces (claude.ai, Claude Code, Desktop) share one budget. You can buy
extra **usage credits** on any paid plan when you hit a limit.

**Estimates** (clearly labeled — not official numbers):

- The Max plan's $100/mo API credits alone are worth ~**10M Sonnet output
  tokens** (or ~50M input tokens) at API rates — the subscription's chat/Claude
  Code allowance is broadly in that class of value, spread over 5-hour buckets.
- A typical agentic-coding turn (conversation + project context + prompt)
  costs **2K–20K tokens** depending on session length. At that rate, even a
  "1×" Pro weekly allowance is plausibly **low tens of millions of tokens per
  week** — heavy daily agent users report hitting 5-hour caps within 1–3 hours
  of continuous Claude Code work.
- The practical ceiling is the **5-hour reset**, not a monthly token budget:
  you get a burst, then wait. Ultra removes the 5-hour cap entirely.

**Local comparison:** no caps of any kind. At the measured 121.8 tok/s, this
rig generates **~0.44M tokens per hour, ~10.5M per day** at full tilt, 24/7 —
roughly a Pro-scale allowance every day, forever, for electricity only. The
only "limit" is your patience and the 131K context window (vs. Claude's 1M).

## Head-to-head: Claude Pro ($20/mo) vs. this local setup

The most common question: *"isn't a $20 subscription cheaper than a GPU?"*

| | Claude Pro ($20/mo) | Local (this setup) |
|---|---|---|
| Price | **$20/mo** (~199 NOK; $17/mo billed annually) — forever | **Electricity only** — no caps, ever |
| Models | Sonnet 5.5 + Opus 5.5 within limits; **Fable 5.2 = purchased usage-credits only** (not in the base allowance) | Qwen4-35B-A3B — good everyday coding, **weaker than Sonnet/Opus on hard reasoning and long-horizon agent work** |
| Token cap | **None published.** Real limits: 5-hour session + weekly reset, both at 1× baseline | Unlimited |
| In practice | Heavy Claude Code users report hitting the 5-hour cap in **1–3 h**; an agentic turn burns 2K–20K tokens, so a hard day ≈ 0.1–1M output tokens before you're locked out *(community estimates — Anthropic publishes no numbers)* | ~10.5M output tokens per 24 h at full tilt |
| Over the cap | Buy usage credits (API-priced: Sonnet ≈ $10/1M output) or upgrade → Max $100/mo | Never |
| Extras | Claude Code included · up to 1M context · claude.ai + Code + Desktop share one budget | Offline, loopback-only, no account |
| Data | Your prompts go to Anthropic's servers | Nothing leaves the machine |

**The break-even math (Norway prices):**

- Pro costs 199 NOK/mo, forever. Local electricity for this rig: 10–47 NOK/mo
  at 1 h/day, 38–189 NOK at 4 h/day, 77–378 NOK at 8 h/day (Tromsø Dec →
  Oslo Dec — see the Norway section below).
- You'd have to run the GPU **~5.5 h/day in December in Oslo** (or ~9 h/day
  on the yearly average) before local electricity alone exceeds the Pro
  subscription. Tromsø and yearly-average prices stay under Pro at *any*
  usage level.
- The GPU itself (~6,000 NOK / ~$600) is sunk: vs. Pro that's a **~30-month
  payback** if you'd otherwise subscribe; if you wouldn't have subscribed at
  all, local's marginal cost is pocket change.
- The trap in Pro's pricing: the caps are invisible until you hit them. One
  heavy agentic morning can end your 5 hours — then it's usage credits or
  nothing until the reset.

**Verdict:**

- **Pro wins if** you want frontier-quality output (Opus/Fable-class
  reasoning), zero maintenance, and a polished agentic harness — and your
  usage fits inside the hidden caps.
- **Local wins if** volume matters more than peak quality — unlimited tokens,
  no rate-limit anxiety, overnight/batch jobs, privacy, offline. At Norwegian
  power prices it's never more expensive than Pro unless you're in the south
  in winter *and* running the GPU all day.
- **The rational mix:** local for the 90% everyday coding, Pro only if you
  regularly need the hard 10% — and note Pro's Fable gating means the *best*
  model still costs extra credits on top of the $20.

## A realistic agentic-coding day

Assume heavy use: **5M input + 0.5M output tokens per day** (typical of a
full day of agent-driven coding with large contexts).

| Option | Cost |
|---|---|
| Sonnet 5.5 API | 5×$2 + 0.5×$10 = **$15/day ≈ $450/mo** |
| Opus 5.5 API | 5×$4 + 0.5×$20 = **$30/day ≈ $900/mo** |
| Claude Max | **$100/mo** flat (usage-capped) |
| **Local (this setup)** | ~1.5 h GPU time ≈ **$0.20–0.50/day**, no caps |

**Break-even on the $600 GPU:**
- vs. Sonnet API at this usage: **~40 days**
- vs. Claude Max: **~6 months**
- After that, local inference is effectively free (electricity only).

## VRAM tiers — what runs where

| VRAM | What fits |
|---|---|
| 8 GB | Smaller quants of 30B-class MoE, or 7–14B dense models |
| **12 GB** | **This setup** — 35B MoE Q4_K_XL, 9.7 GB resident, 131K ctx |
| 16–24 GB | Higher quants, longer context, vision + bigger KV resident |
| 2×24 GB+ | 70B-class dense or larger MoE at good quants |

### All GPU scenarios at a glance

Every card this repo speaks to, side by side — **measured** numbers are real
benchmarks, **estimated** ones are spec extrapolations (see the caveats below).
Run `python scripts/setup_gpu.py` to auto-detect your card and get the exact
pack + flags.

| Card | VRAM | Model | Decode | Prefill | Power (TGP) | Status |
|---|---|---|---|---|---|---|
| **RTX 3080 12 GB** *(default)* | 12 GB | Qwen4-35B-A3B Q4_K_XL | **121.8 tok/s** | 3,606 tok/s | 320 W | ✅ measured |
| RTX 3060 12 GB | 12 GB | Qwen4-35B-A3B Q4_K_XL (tight) | ~50–60 tok/s | ~1,400–1,500 tok/s | 170 W | 🔶 estimated |
| RTX 3060 Ti 8 GB | 8 GB | 35B w/ RAM spill *(or 180B offload)* | ~25–45 tok/s *(180B: 52–82)* | ~900–1,300 tok/s | 170 W | 🔶 est. / ✅ 180B measured |
| RTX 3060 8 GB | 8 GB | smaller quant / RAM spill | ~20–40 tok/s | ~800–1,200 tok/s | 170 W | 🔶 estimated |
| RTX 3050 8 GB | 8 GB | smaller quant / RAM spill | ~15–35 tok/s | ~600–900 tok/s | 130 W | 🔶 estimated |

**Which one should you install?**

- **3080 12 GB** → the pack this repo benchmarks. `python scripts/setup_gpu.py`
  prints the exact flags; then `strata launch` → pick `qwen4-35b-a3b-ud-q4_k_xl`.
- **3060 12 GB** → same pack, but drop `--kv-resident` to 8192 and keep context
  moderate. Still a very usable daily driver at ~half the speed on ~half the power.
- **3060 / 3060 Ti 8 GB** → the Q4_K_XL pack does **not** fit. Use a smaller
  quant, or let Strata spill MoE experts to system RAM. The RAM-offload path is
  proven: the same stack runs a **180B** MoE on a 3060 Ti 8 GB at 52–82 tok/s
  (measured — see [strata-flash-next-egpu](https://github.com/emoubarak/strata-flash-next-egpu)
  and the section below).
- **3050 8 GB** → same 8 GB story as the 3060 8 GB but a step slower (224 GB/s
  vs 240, 2,560 vs 3,584 cores): expect ~15–35 tok/s with expert spill to RAM.
  Fine for chat and light coding; not the card for heavy agentic runs. The 6 GB
  3050 (168 GB/s, 70 W) is weaker still — drop to a 7–9B dense model instead.

### RTX 3080 12 GB vs RTX 3050 8 GB — head-to-head

The two cards people ask about most. The **3080 12 GB is the default reference**
this repo benchmarks; the 3050 8 GB is the budget entry point. Same Ampere family,
very different outcomes.

| | **RTX 3080 12 GB** *(default)* | RTX 3050 8 GB |
|---|---|---|
| GPU | GA102-220 (Ampere) | GA107 (Ampere) |
| CUDA cores | 8,960 | 2,560 |
| Memory | 12 GB GDDR6X, 384-bit | 8 GB GDDR6, 128-bit |
| Bandwidth | **912 GB/s** | 224 GB/s |
| TGP (repo baseline) | 320 W | 130 W |
| **Model that fits** | Qwen4-35B-A3B Q4_K_XL | smaller quant / RAM spill |
| **Decode** | **121.8 tok/s** ✅ measured | ~15–35 tok/s 🔶 estimated |
| **Prefill** | 3,606 tok/s | ~600–900 tok/s |
| **35B pack (9.7 GB) fits?** | ✅ yes — 131K context | ❌ no — experts spill to RAM |

**Bottom line:** the 3080 has **~4× the bandwidth** (912 vs 224 GB/s) and **~3.5×
the cores**, and its 12 GB holds the full 35B pack resident. The 3050's 8 GB can't
fit Q4_K_XL, so it leans on system-RAM expert spill — fine for chat and light
coding (~15–35 tok/s), but not the card for heavy agentic runs. The 3080 is the
one to get if you can; the 3050 is a "make it work" fallback.

### RTX 3060 (8 or 12 GB) — estimated tokens

**Not measured** — extrapolated from the measured 3080 run using spec ratios:
memory bandwidth 360 GB/s (12 GB, 192-bit) or 240 GB/s (8 GB, 128-bit) vs the
3080 12 GB's 912 GB/s, and 3,584 CUDA cores vs 8,960 (~0.40× compute). Decode is
bandwidth-bound, prefill compute-bound:

| | RTX 3080 12 GB (measured) | RTX 3060 12 GB (est.) | RTX 3060 8 GB (est.) |
|---|---|---|---|
| Decode | 121.8 tok/s | **~50–60 tok/s** | **~20–40 tok/s** |
| Prefill | 3,606 tok/s | ~1,400–1,500 tok/s | ~800–1,200 tok/s |
| TTFT (short / 6.9K prompt) | 0.47 / 1.95 s | ~1.0 / ~4.5 s | ~1.3 / ~6 s |
| Fits Q4_K_XL pack (9.7 GB)? | yes | yes, tight (lower `--kv-resident`) | **no** |

- **3060 12 GB:** the pack fits (9.7 GB resident + 2 GB reserve ≈ 11.7 of 12 GB)
  but with little headroom — drop `--kv-resident` to 8192 and keep context
  moderate. Still a very usable daily driver at ~half the 3080's speed on
  ~half the power (170 W vs 320 W TGP).
- **3060 8 GB:** the Q4_K_XL pack does **not** fit. Use the compact pack or a
  smaller quant, or let Strata spill MoE experts to system RAM — the second
  option is why the estimate is a wide range: expert traffic then crosses
  PCIe/RAM instead of VRAM and decode can land anywhere in ~20–40 tok/s
  depending on how much stays resident and your RAM speed.
- Energy per token rises (~1.5× the 3080's 1.03 kWh/MTok) because the card is
  slower, not because it draws more — absolute cost stays pocket change.

Treat all 3060 numbers as order-of-magnitude planning figures, not promises.

![GPU tiers for Qwen4-35B-A3B Q4](assets/gpu-tiers.png)

### Real-world proof: a 3060 Ti running a 180B MoE over RAM (measured)

The estimates above are extrapolations. For a **measured** 3060-class + Strata
reference, see **[emoubarak/strata-flash-next-egpu](https://github.com/emoubarak/strata-flash-next-egpu)**:
**Qwen3.8-Flash-Next 180B** (~6B active MoE, Q2_0, ~66 GB) running on an
**RTX 3060 Ti 8 GB** over OCuLink (PCIe Gen4 x4), with the MoE experts
offloaded to **~41–45 GB of system RAM**. Nothing estimated — dated benchmarks
in the repo.

| Test (Gen4 link, 64k ctx) | Prompt read | Generation |
|---|---:|---:|
| Long prompt (7,893 tok) | **~390 t/s** | 52–55 t/s |
| Code rewrite (931 tok) | ~209 t/s | **82 t/s** (97% draft acceptance) |

Why this matters for the 3060 story above:

- **It validates the RAM-offload escape hatch.** The 8 GB estimate above leans on
  "let Strata spill MoE experts to system RAM" — this repo proves that path works
  in practice, and scales far beyond our 35B: a **180B** model on the same 8 GB
  card, at usable speeds.
- **Decode is CPU/VRAM-bound, not PCIe-bound.** Even at a healthy 6.68 GB/s link,
  `--pcie-frac 0` (no expert streaming over PCIe during decode) wins — the same
  reason the 3060 8 GB estimate is wide: what matters is how much stays resident
  and your RAM speed, not the PCIe generation.
- **The 3060 Ti is the stronger sibling.** 4,864 CUDA cores / 448 GB/s vs the
  plain 3060's 3,584 / 360 GB/s — so treat the repo's numbers as a *floor* for a
  Ti, and the plain-3060 estimates above as the conservative case.
- **Two config traps are load-bearing** (from the repo): `STRATA_PREFILL_CPU_SHARE=1`
  (without it, long reads collapse to ~140 t/s) and keeping 9+ expert layers off
  the card (9 layers = `cudaMalloc failed` at 7.6/8 GB used).

There's also a follow-up on the same mini PC with an **RTX 3080 20 GB**
([emoubarak/strata-flash-next-rtx3080-20gb](https://github.com/emoubarak/strata-flash-next-rtx3080-20gb)):
~2,000 t/s prompt reads, 110–204 t/s generation — a useful ceiling marker for how
far this model family scales when VRAM stops being the bottleneck.

**Bottom line for 3060 owners:** the 35B Q4 pack is the comfortable daily driver
(12 GB card) or a tight fit with RAM assist (8 GB card); and if you ever outgrow
it, the same Strata + RAM-offload stack reaches 180B-class models on the very
same card. Cost story is unchanged — it's still electricity only, no caps.

## Multi-GPU rigs (if you meant 8+ GPUs)

The Strata engine used here is **single-GPU**. An 8-GPU box changes the math
differently: it's a throughput/serving play (many concurrent users, or
70B–400B+ models), not a per-token cost play for one developer. At ~$1–2k per
used GPU, an 8-GPU rig costs $8–16k — that's years of Claude Max. For a
single developer, one 12 GB card + a 35B MoE is the sweet spot; the rig only
pays off if you're serving many people or need frontier-scale models locally.

## Norway: Claude subscription vs. local with Norwegian power prices

Norway has some of the cheapest power in Europe — but it's **spot-based and
seasonal**, so the answer depends on which price area and which month.

**Actual 2026 Nord Pool spot prices** (elspot.nu, øre/kWh, excl. VAT/grid/tax):

| | NO1 Oslo | NO2 Kristiansand | NO3 Trondheim | NO4 Tromsø | NO5 Bergen |
|---|---|---|---|---|---|
| Dec 2026 (this month) | 248 | 260 | 145 | **25** | 249 |
| 2026 yearly average | 137 | 142 | 102 | **37** | 136 |

2026 extremes: high 406 øre (Dec 4, NO2), low **−4 øre** (Apr 12, NO4) —
spring afternoons in the north occasionally pay you to consume power.

**All-in estimate** = spot × 1.25 (VAT) + ~40 øre (grid fee + consumption tax):
- Dec, NO1/NO2/NO5: **~3.50 NOK/kWh** (~$0.35)
- 2026 avg, NO1: ~2.11 NOK/kWh (~$0.21)
- Dec, NO4: **~0.71 NOK/kWh** (~$0.07) · 2026 avg NO4: ~0.86 NOK/kWh

**Local energy demand (measured):** 121.8 tok/s at ~450 W → **~1.03 kWh per
million output tokens**. The GSQ-RCO-IQ3_XXS build at 171.4 tok/s needs **~0.73
kWh** for the same million tokens. At USD/NOK 9.95:

| Scenario | All-in price | UD-Q4_K_XL (1.03 kWh) | GSQ-RCO-IQ3_XXS (0.73 kWh) |
|---|---|---|---|
| Dec 2026, NO1/2/5 (peak) | 3.50 NOK/kWh | ~3.6 NOK ($0.36) | **~2.6 NOK ($0.26)** |
| 2026 avg, NO1 | 2.11 NOK/kWh | ~2.2 NOK ($0.22) | ~1.5 NOK ($0.15) |
| Dec 2026, NO4 | 0.71 NOK/kWh | ~0.7 NOK ($0.07) | **~0.5 NOK ($0.05)** |
| Claude Sonnet 5.5 API | — | 100 NOK ($10) | 100 NOK ($10) |
| Claude Fable 5.2 API | — | 400 NOK ($40) | 400 NOK ($40) |

**Monthly electricity bill by usage** (GPU load hours, 0.45 kW):

| Usage | Dec NO1 | Avg NO1 | Dec NO4 | Claude Pro | Claude Max |
|---|---|---|---|---|---|
| 1 h/day | 47 NOK | 28 NOK | 10 NOK | 199 NOK | 995 NOK |
| 4 h/day | 189 NOK | 114 NOK | 38 NOK | 199 NOK | 995 NOK |
| 8 h/day | 378 NOK | 228 NOK | 77 NOK | 199 NOK | 995 NOK |

### Verdict: feasible?

**Yes — on pure cost, local wins everywhere in Norway.** Even in the most
expensive case (December, Oslo, GPU flat-out 8 h/day ≈ 378 NOK/mo), you pay
**less than half** of Claude Pro (199 NOK) only at ~4 h/day; at 8 h/day you
still pay ~38% of Max (995 NOK). In NO4/Tromsø or on the 2026 average, local
inference costs **pocket change** (10–80 NOK/mo) regardless of usage.

- **Break-even on the ~6,000 NOK GPU:** vs. Claude Max ≈ 6 months; vs. Pro ≈
  30 months; vs. Sonnet API at heavy agentic use ≈ 2 weeks.
- **Norwegian superpower — spot volatility:** with a spotpris-avtale (hourly
  spot contract), heavy/batch work (prefill-heavy jobs, overnight agent runs)
  can be scheduled into cheap hours. Spring in NO4 has seen *negative* prices;
  December peaks hit 400+ øre. Shifting 30% of load to off-peak hours cuts the
  bill further.
- **The catch is quality, not cost:** Claude Fable/Opus 5.x still beat a local
  35B MoE at Q4 on hard reasoning and long-horizon agentic work. The
  subscription buys frontier capability + zero maintenance; local buys
  privacy, no caps, offline use, and a ~zero marginal cost.
- **Rational setup for Norway:** local Qwen4-35B for everyday coding and
  overnight/batch jobs (cheap power, no limits), Claude Pro/Max only for the
  hard frontier tasks — or skip the subscription entirely if the local model
  covers 90% of your work.

*Spot data: elspot.nu (Nord Pool, 2026). FX: 1 USD = 9.95 NOK (Dec 4, 2026).
All-in prices are estimates — actual grid fees vary by network company.*

## US & UK: the same math with local prices

Average residential electricity prices (Dec 2026):

| Country | Price | Source | All-in $/kWh |
|---|---|---|---|
| 🇺🇸 US (national avg) | 18.17¢/kWh | EIA Nov 2026 STEO (2026 projection) | $0.18 |
| 🇺🇸 US range | 7.9¢ (North Dakota) – 38¢ (Hawaii) | EIA by state | $0.08 – $0.39 |
| 🇬🇧 UK (Ofgem cap, Oct–Dec 2026) | 26.32p/kWh + 54.83p/day standing charge | Ofgem price cap | ~$0.34 |
| 🇳🇴 Norway, Dec NO1 (for reference) | ~3.50 NOK/kWh all-in | elspot.nu estimate | ~$0.35 |

FX: 1 GBP = 1.295 USD (Dec 4, 2026). At the measured **1.03 kWh per million
output tokens** (UD-Q4_K_XL) and **0.73 kWh** (GSQ-RCO-IQ3_XXS):

| Region | UD-Q4_K_XL | vs. Sonnet 5.5 ($10) | GSQ-RCO-IQ3_XXS | vs. Sonnet 5.5 ($10) | vs. Fable 5.2 ($40) |
|---|---|---|---|---|---|
| US national avg | **~$0.19** | 53× cheaper | **~$0.13** | 76× cheaper | 305× cheaper |
| US cheapest state (ND) | ~$0.08 | 123× cheaper | ~$0.06 | 174× cheaper | 694× cheaper |
| US most expensive (HI) | ~$0.39 | 26× cheaper | ~$0.28 | 36× cheaper | 144× cheaper |
| UK (cap rate) | **~$0.35** (£0.27) | 28× cheaper | **~$0.25** (£0.19) | 40× cheaper | 161× cheaper |
| Norway Dec, Oslo | ~$0.36 | 28× cheaper | ~$0.26 | 39× cheaper | 156× cheaper |

### The electricity bill vs. Claude subscriptions

Same measured basis as the Norway section: **0.45 kW under load** (121.8 tok/s
at ~450 W at the wall). Monthly bill at US and UK prices, next to what the
same money buys on Anthropic's plans.

These rows are **identical for the GSQ build** — the bill tracks GPU-hours, not
tokens. A faster model at the same wall draw costs the same per hour; it just
produces more tokens inside those hours.

| GPU usage | Energy/mo | US avg ($0.18/kWh) | UK (~$0.34/kWh) | vs. Pro ($20)¹ | vs. Max ($100)¹ | vs. Ultra ($200)¹ |
|---|---|---|---|---|---|---|
| 1 h/day | 13.5 kWh | **$2.43** | **$4.59 (£3.54)** | 12% of Pro | 2% of Max | 1% of Ultra |
| 4 h/day | 54 kWh | **$9.72** | **$18.36 (£14.18)** | 49% of Pro | 10% of Max | 5% of Ultra |
| 8 h/day | 108 kWh | **$19.44** | **$36.72 (£28.36)** | ≈ Pro | 19% of Max | 10% of Ultra |
| 16 h/day | 216 kWh | **$38.88** | **$73.44 (£56.71)** | 1.9× Pro | 39% of Max | 19% of Ultra |
| 24 h/day (24/7) | 324 kWh | **$58.32** | **$110.16 (£85.07)** | 2.9× Pro | 58% of Max | 29% of Ultra |

¹ Ratio columns use the US average rate. UK ratios run ~1.9× higher — e.g. UK
24/7 = 110% of Max but only 55% of Ultra.

**Break-even — the daily GPU hours where local electricity equals each plan:**

| Plan | US avg | UK |
|---|---|---|
| Pro ($20/mo) | ~8.2 h/day | ~4.4 h/day |
| Max ($100/mo) | ~41 h/day — *never* (a day has 24 h) | ~21.8 h/day |
| Ultra ($200/mo) | never possible | never possible (~43.6 h/day needed) |

**Or read it the other way — how much local GPU one month of subscription
buys:** Pro = 247 GPU-hours in the US (8.2 h every day for a month) but only
131 h in the UK (4.4 h/day) · Max = 1,235 h US / 654 h UK · Ultra = 2,469 h US
/ 1,307 h UK.

![Electricity vs. Claude subscriptions — US & UK](assets/usuk-subscriptions.png)

Takeaways:

- **US:** electricity is so cheap that 24/7 operation ($58/mo) still costs
  less than Max. Only at ~8 h/day does the bill merely *match* Pro — and
  unlike Pro, the local hours have no caps and no reset clock.
- **UK:** the Ofgem-capped rate makes 4 h/day ≈ the price of Pro, and even
  24/7 operation ($110/mo) only edges past Max — for *unlimited, uncapped*
  tokens. The break-even against Max (~21.8 h/day) is reachable only by people
  running agents around the clock.
- **The subscription comparison flatters Claude on quality, not value:** Pro
  and Max buy frontier models with hidden caps; the electricity column buys
  unlimited tokens on a local 35B MoE. The honest framing (see the Pro
  head-to-head above): local for volume, subscription for the hard 10%.
- UK standing charge (54.83p/day ≈ £16.45/mo) is paid regardless of usage —
  it's not a marginal cost of local inference, but it does raise UK baseload
  above the unit rate.

## The honest part

- **Claude's frontier models (Fable/Opus 5.x) are better** than a local 35B
  MoE at Q4 on hard reasoning, long-horizon agentic work, and tool use. If
  output quality is everything and budget is not, the API wins.
- **Local wins on**: privacy (loopback-only, nothing leaves the machine),
  zero marginal cost, no rate limits, 24/7 availability, offline use, and
  unlimited context experiments.
- **The pragmatic mix** many developers land on: local model for everyday
  coding/chatter (this setup), frontier API for the hard 10%.

*Prices checked December 7, 2026 against platform.claude.com/docs and
claude.com/pricing. Electricity rate assumed $0.30/kWh — adjust for your
region; at $0.15/kWh the local numbers halve, at $0.45/kWh they rise ~50%.*