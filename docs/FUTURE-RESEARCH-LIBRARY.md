# Future: a crop research library for growers and agronomists

**Status: plan only (December 2026). Nothing here is built yet.** This is
"Part 2" work, after the first winter grower sessions.

## Why

A retired North Dakota farmer described how growers keep up: they read farm
magazines, go to farm conferences and work with agronomists. Lynn's
Precision Medicine MCP project handles the same need with "literature"
MCP servers that search papers. This plan asks what that pattern would look
like here, and whether it is worth it.

The app today answers from **your records**: every number is checked
against the farm files. A research library would add a second kind of
evidence:

| Evidence | Tells you | Example |
|---|---|---|
| Your records (built) | What happened on your farm | How much nitrogen West 120 got in 2024, and its yield |
| Research library (planned) | What usually works in North Dakota | NDSU's fertilizer tables (SF882) for corn after soybean |

## Should we build it?

| For | Against |
|---|---|
| Closer to how growers actually decide (records plus advice) | Adds a 7th MCP server, more setup and demo time |
| Serves agronomists as well as growers | Model-written research summaries can't be checked the way yields are |
| Reuses the NDSU sources already picked for fine-tuning | NDSU copyright limits what can be copied and shared |

**Decision (Lynn, 2026-12-19): not now. Build as Part 2 later.**

## Rules if it is built

- Research shows as **cited links with a short quote**, in its own panel,
  never blended into the green records-checked answer.
- The model may point to a quote but never restates a research number as
  if it were a farm fact.
- Works offline: no internet needed in the session room.
- Same model rule as the rest of the repo: no Chinese models (Qwen,
  DeepSeek and others), no Llama, no Mistral, no gpt-oss.

## Two audiences

| | Growers | Agronomists |
|---|---|---|
| Wants | A plain answer and where it came from | The source, the trial details, the date |
| Shows | One quote, publication name, link | Several quotes, table or page reference, year |
| Sources | NDSU Extension pubs, later magazines | NDSU pubs, variety trials, later research papers |

## Phase 1: a saved NDSU Extension library (offline RAG)

Yes, this is a **RAG** pattern (retrieval-augmented generation): find the
most relevant passages first, then give them to the model with the
question. Nothing is trained into the model.

1. Save a small set of NDSU Extension PDFs (about 10-20) in a local folder,
   such as SF882 fertilizer tables, SF722 corn, SF712 wheat and the weed and
   pest guides. Store whole, unchanged files, as NDSU's copyright footer asks.
2. A script splits each PDF into passages and builds a local search index
   (keyword search first; a small local embedding model later if needed).
3. A new `mcp-research-library` server offers one tool, such as
   `search_research(question, crop)`, returning the top passages with
   publication, page and link.
4. The web app shows those as a "What the research says" panel under the
   checked answer.
5. Add a few eval questions that check the right publication is cited and
   the quote really appears in it (checked by code, like the 9 checks).

Before sharing the saved PDFs outside Lynn's Mac, ask
NDSU.permission@ndsu.edu, or use links only and let each user download the
PDFs themselves.

### Tie-in with fine-tuning

[FUTURE-FINE-TUNING.md](FUTURE-FINE-TUNING.md) plans to train Gemma on the
same NDSU sources. RAG should come **first, and may replace it**:

| | RAG (this plan) | Fine-tuning |
|---|---|---|
| Model changes | No | Yes, new weights |
| Can cite the exact page | Yes | No, only what it remembers |
| Update with a new pub | Add the PDF, rebuild the index | Retrain |
| Copyright | Quotes and links | Training use needs NDSU's OK |
| Teaching lesson | "Look it up, show the source" | "A tuned model beats a general one" |

A good teaching demo could run both on the same ND questions and compare.

## Phase 2: a farm magazine digest (riskiest part)

The same farmer said **"there are too many magazines to read."** A server
that gathers farm magazine articles and lets a grower ask in plain words
("what's new on soybean aphid this year?") fits that need well. It is also
the hardest part to do properly.

| Issue | Why it matters | Likely answer |
|---|---|---|
| Copyright | Articles belong to the publishers | Store headline, link, date and the feed's own summary, not full text |
| Paywalls | Some magazines need a subscription | Link out; the grower reads it with their own login |
| Freshness | Needs internet to update | Refresh the saved list before a session, search it offline |
| Quality | Opinion and ads mixed with research | Label the source type; never mix into the checked answer |

Many farm publications offer RSS feeds (see
[Feedspot's list of agriculture news feeds](https://rss.feedspot.com/agriculture_news_rss_feeds/)),
so a first version could be: collect RSS headlines, links and summaries
into a local file, search them, and answer with a short list of article
links. Each publisher's terms should be read before adding its feed.

## Existing MCP servers (checked 2026-12-19)

None of these is grower-focused, so a small server of our own is still
likely. They could serve the agronomist side later.

| Server | What it does | Fit |
|---|---|---|
| [OpenAlex MCP server](https://mcpservers.org/tr/servers/cyanheads/openalex-mcp-server) ([npm version](https://app.unpkg.com/openalex-mcp@0.1.7/files/README.md)) | Search all science papers, agronomy included | Agronomists; too academic for growers; needs internet |
| [AgBioData MCP](https://github.com/adamjohnwright/agbiodata-mcp) | Crop genomics databases | Research only |
| [agriculture-mcp-server](https://github.com/AiAgentKarl/agriculture-mcp-server) | Soil, weather and crop statistics | Data, not literature |
| Grower sources (NDSU Extension, farm magazines, conference proceedings) | | No MCP server found |

## Open questions

- [ ] Which 10-20 NDSU publications go in the first library?
- [ ] Ask NDSU (NDSU.permission@ndsu.edu) about saving and quoting
      Extension PDFs, or wait for NDSU data access
- [ ] Which magazines do ND growers actually read? Ask growers in the winter
      sessions
- [ ] Does the agronomist view need research papers (OpenAlex), or are NDSU
      pubs enough?
