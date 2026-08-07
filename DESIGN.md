# DSDS Design Notes (v0.1)

## What this is

A **decision simulator** for data structures education. Students practice:

```
Problem → Constraints → Trade-offs → Decision → Justification
```

not Theory → Memorize name → Code template.

## Core modules

| Module | Role |
|--------|------|
| `models/case.py` | Case Design Grammar (the educational unit) |
| `models/dna.py` | Decision DNA — hidden engineering profile |
| `models/taxonomy.py` | Decision categories + cognitive levels |
| `engine/` | Socratic runner (pipeline, journal) |
| `cases/` | Gold-standard handcrafted cases |
| `quality/` | Rubric that rejects quiz-like cases |
| `cli.py` | `list` / `run` / `validate` / `dna` |

## How a case teaches (scored MCQ loop)

1. **Story first** — realistic product pressure, no structure names in the prompt.
2. **Setup MCQs** — what is the job? what is hot?
3. **Progressive constraint stages** — each stage is a 3–4 option decision.
4. **Pick A/B/C/D → score 1–5 immediately** — farther from best judgment = lower score + why.
5. **If not 5, show the best option** — learning happens in the gap.
6. **Running total** after every decision; final % + avg closeness /5.
7. **Closing + reflection MCQs** — lock design; transfer check.
8. **Code/debrief last** — names structures only after scoring.

## Gold arc: PulseChat + Dispatch

| Case | Pattern | Emergent structures (debrief) |
|------|---------|-------------------------------|
| `recent_chats` | Ordering + bounded recency | OrderedDict / deque+map (LRU-shaped) |
| `notify_priority` | Priority handling | Heap PQ or bucket multi-queue |
| `trending_topics` | Frequency + top-K + window | Map + heap; sketches under memory pressure |
| `undo_send` | Undo history | Stack / dual-stack + command objects |
| `campus_routing` | Connectivity | Adjacency list; BFS → Dijkstra |

Episodes share a product so structures feel like **software evolution**, not chapters.

## Quality bar

`python -m dsds validate` enforces:

- ≥3 progressive stages, ≥1 forces reconsideration
- ≥2 candidates, ≥1 strong fit
- misconceptions or traps
- no structure spoilers in story/problem
- DNA with dominant dimensions
- reflection, instructor notes, extension

## What v0.1 deliberately skips

- Frontend / LMS integration
- LLM multi-agent case generator (architecture is specified in the vision doc)
- Student analytics / persistence of journals
- Automated grading of free-text answers (journals are the artifact)

## Next milestones

1. Five more gold cases (caching, hierarchy, range queries, streaming join, dedup).
2. Journal export (markdown/json) for instructors.
3. LLM pipeline: DNA → scenario → constraints → Socratic prompts → reviewer.
4. Lightweight web runner later — core stays pure Python.
