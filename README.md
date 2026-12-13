# gepa-text2sql

Does automatic prompt optimization (GEPA) make a small model better at text-to-SQL
on databases it has never seen, and how much of the gain comes from written feedback
versus a bare score?

## Setup

1. Download the BIRD Mini-Dev package (SQLite version) from https://github.com/bird-bench/mini_dev
2. Unzip it anywhere inside `data/`
3. `python bird.py` (self-check, no data needed)
4. `python step1_check.py` (writes `split.json` and the cached answer key `gold.pkl`)

## Dataset notes

- Split by database (stratified by difficulty) so test schemas are never seen during optimization.
- Mini-Dev lists questions 137 and 138 twice; duplicates are dropped (498 unique).
- Questions whose gold SQL fails or takes over 60s on SQLite are excluded (701 and 518), leaving 496.
  A model query that slow could not be graded fairly within a reasonable time limit.

## Progress

- [x] Step 1: harness (load data, run SQL safely, score, split by database)
- [ ] Step 2: zero-shot baseline
- [ ] Step 3: agent with retry loop
- [ ] Step 4: feedback metric + GEPA
- [ ] Step 5: ablation (score only vs feedback)
- [ ] Step 6: failure analysis and writeup
