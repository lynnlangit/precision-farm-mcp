# Future: fine-tuning Gemma on North Dakota crop knowledge

**Status: plan only (December 2026). Nothing here is built yet.** The app
still uses stock `gemma3:4b`.

## Why

The grower sessions teach why a model trained for your own field of work
can beat a general one. The plan: give the same small open model a short
extra training run (a LoRA) on North Dakota agronomy, score it before and
after, and show the difference side by side.

A grower's own farm records stay out of training. The app keeps reading
them through the MCP servers, as it does now.

## Data sources

Public data is enough to start. NDSU data can replace or extend it later.

| Source | What it covers | Format | Training use |
|---|---|---|---|
| [USDA NASS Quick Stats](https://catalog.data.gov/dataset/quick-stats-agricultural-database-api) | ND state and county acreage, yield, production, price, weekly crop progress | API (free key) or CSV; also the [ND Annual Bulletin](https://www.nass.usda.gov/Statistics_by_State/North_Dakota/Publications/Annual_Statistical_Bulletin/2025/ND-Annual-Bulletin25.pdf) PDF | Yes: public domain (CC0 on data.gov) |
| [NDAWN](https://ndawn.ndsu.nodak.edu/help-overview.html) | 200+ weather stations since 1989: temperature, rain, soil temperature, wind, evapotranspiration, crop growing degree days | Hourly, daily and monthly tables on the web | Likely yes: free to the public, with an "as is" disclaimer and no license text. Weather readings are facts; cite NDAWN |
| [NDSU variety trials](https://www.ndsu.edu/agriculture/extension/publications/north-dakota-hard-red-spring-wheat-variety-trial-results-2025-and-selection) (wheat, soybean, corn, barley) | Yield, protein, test weight, lodging, disease by variety and location | PDF tables and per-location pages | The numbers, yes. Don't copy the text |
| [NDSU Extension publications](https://www.ndsu.edu/agriculture/extension/publications/north-dakota-fertilizer-recommendation-tables-and-equations) (SF882 fertilizer tables, SF722 corn, SF712 wheat, pest and weed guides) | Fertilizer rates, planting, pests, weeds | PDF and web pages | Limited: see below |

NDSU Extension material is NDSU's copyright. NDSU's
[policy page](https://www.ndsu.edu/vpag/copyright-creative-commons-and-fair-use-guidelines)
describes a non-commercial, attribution, share-alike Creative Commons
license, while older publication footers allow
[copying only in full and unchanged](https://www.ag.ndsu.edu/nwfm/copyright).
Other uses need a request to NDSU.permission@ndsu.edu. So the plan is to:

- build the training pairs from the numbers in the tables, written in our
  own words, with the publication cited in each answer
- keep the trained model private until NDSU agrees

## Training set

The set is about 450 short Q&A pairs. A script generates them from the source
tables, so every number in an answer comes from a cited row. This works like
the app's own answers, where the green sentence is written by code from the
records and checked.

| Category | Example question | Built from | Pairs |
|---|---|---|---|
| Fertilizer rates | How much N for corn after soybean in eastern ND at a 180 bu goal? | SF882, SF722, SF712 | 90 |
| Variety performance | Which HRS wheat varieties yielded best at Langdon in 2025? | NDSU variety trials, 2023-2025 | 100 |
| County and state stats | What was the average soybean yield in Cass County in 2024? | NASS Quick Stats | 80 |
| Planting and progress | When is corn typically 50% planted in ND? | NASS crop progress | 40 |
| Weather and growing degree days | How many corn GDD did Carrington get in 2025? | NDAWN | 60 |
| Pests and weeds | When should I scout for soybean aphid in ND? | NDSU Crop and Pest Report, weed guide | 40 |
| Honest limits | What will wheat prices be next July? | Hand-written: says it doesn't know | 40 |

Each pair is one JSONL line in chat format. Each fact gets 2-3 question
wordings, and each answer ends with its source, such as `(NDSU SF882, 2023)`.
Crops to start with: hard red spring wheat, soybean and corn. Canola,
sunflower and sugarbeet can come later.

## Training on a Mac

A Mac with Apple silicon and 32 GB is enough for a LoRA on Gemma 3 4B with
Apple's MLX. No cloud machine is needed (a GCP GPU VM is the fallback).

1. Accept the Gemma license on Hugging Face and download
   `google/gemma-3-4b-it` (about 8 GB).
2. Install `mlx-lm` with uv in its own training folder, kept out of the app
   and CI.
3. Train with `mlx_lm.lora` on the JSONL (90/10 train/validation split),
   batch size 4, about 600 steps. Rough guess: 20-40 minutes on an M4.
4. Fuse the adapter into the model with `mlx_lm.fuse`.
5. Build the Ollama model:
   `ollama create gemma3-nd:4b --quantize q4_K_M` from the fused folder. If
   Ollama won't import it, convert to GGUF with llama.cpp first.
6. Try it with `farm-cli --model gemma3-nd:4b`. The grower web app stays on
   stock Gemma unless the eval says otherwise.

Gemma's terms allow fine-tuning; the new model carries the same terms.

## Before and after eval

`farm-evals` can't show a gain on its own: stock Gemma passed all 19
questions it had in November 2026 (33 now, with eval 16 and Farm 2), and
those questions test reading the farm records, not ND knowledge.
So a second eval is added, and `farm-evals` stays as a check that nothing
broke.

| Eval | Questions | Graded by | What it shows |
|---|---|---|---|
| ND knowledge (new) | 60 held out from training, about 8 per category | Script: number within a small tolerance, right variety or county named, or an honest "I don't know" | Gain: `gemma3:4b` vs `gemma3-nd:4b` |
| Made-up answers (new) | The same 60 | Script: wrong numbers stated confidently | Whether training cut made-up answers |
| `farm-evals` (existing) | All 33 questions (16, plus 5 on Farm 1A and 12 on Farm 2) | Existing answer key | No loss on the app's main job |

The results go in one side-by-side table like [MODELS.md](MODELS.md), with
these columns: model, ND score, made-up answers, `farm-evals` score and
average seconds.

## Sharing the trained model

The full model is too big for this repo. The repo holds the recipe, and a
model host holds the weights once NDSU agrees.

| What | Size | Where | When |
|---|---|---|---|
| Recipe: Q&A data, scripts, Modelfile | A few MB | This repo | When built |
| LoRA adapter only, on top of stock `gemma3:4b` | Tens of MB | This repo or a release | Test first: Ollama's adapter support for Gemma 3 isn't confirmed |
| Full model, `ollama pull` like Gemma | About 3 GB at 4-bit | Ollama registry | After NDSU permission |
| Copy with a model card naming sources and Gemma terms | 3-8 GB | Hugging Face | After NDSU permission |

Until then, grower sessions run the fine-tuned model from the presenter's
Mac.

## Before starting

- [ ] Ask NDSU (NDSU.permission@ndsu.edu) about training on Extension
      material and sharing the result, or wait for NDSU data access
- [ ] Get a free NASS Quick Stats API key, kept out of the repo
- [ ] Confirm the starting crops: wheat, soybean, corn
