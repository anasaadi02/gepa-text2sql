"""Step 1: look at the exam before any student takes it.

Runs every gold query, prints stats, and writes split.json (which databases
are for training, validation and testing). Run it once; keep split.json fixed forever.
"""
import json
import pickle
import time
from collections import Counter
from itertools import combinations

from bird import db_path, execute, load_examples, schema_to_text

examples = load_examples()
print(f"{len(examples)} questions")
print("per database:", dict(Counter(e["db_id"] for e in examples)))
print("per difficulty:", dict(Counter(e["difficulty"] for e in examples)))

MAX_GOLD_S = 60  # answers slower than this are excluded: a model query that slow couldn't be graded fairly
failed, empty, slow, gold = [], [], [], {}
for e in examples:
    t = time.time()
    rows, err = execute(db_path(e["db_id"]), e["SQL"], limit_s=MAX_GOLD_S)
    dt = time.time() - t
    if err:
        failed.append((e["question_id"], err))
        continue
    gold[e["question_id"]] = rows  # the cached answer key
    if not rows:
        empty.append(e["question_id"])
    if dt > 2:
        slow.append((e["question_id"], round(dt, 1)))

pickle.dump(gold, open("gold.pkl", "wb"))  # later steps grade from this file, never re-run gold SQL
print(f"\nexcluded (gold fails or takes >{MAX_GOLD_S}s): {len(failed)}", failed)
print(f"cached answer key: {len(gold)} questions -> gold.pkl")
print(f"gold queries with EMPTY results: {len(empty)}  <- any broken query returning nothing would score as correct on these")
print(f"slow gold queries (>2s): {slow}")

print("\nschema size per database (~tokens = chars/4):")
for db in sorted({e["db_id"] for e in examples}):
    print(f"  {db:30} ~{len(schema_to_text(db_path(db))) // 4} tokens")

# Split by DATABASE, not by question, so the test set has schemas the model never saw.
# Stratified: try every 3-test / 2-val combination and keep the one whose difficulty mix
# and size are closest to the whole dataset (so test isn't accidentally easier than train).
dbs = sorted({e["db_id"] for e in examples})
per_db = {db: Counter(e["difficulty"] for e in examples if e["db_id"] == db) for db in dbs}
overall = Counter(e["difficulty"] for e in examples)


def gap(names, target_share):
    c = sum((per_db[d] for d in names), Counter())
    n = sum(c.values())
    mix = sum(abs(c[k] / n - overall[k] / len(examples)) for k in overall)
    return mix + abs(n / len(examples) - target_share)


best = min(
    ((t, v) for t in combinations(dbs, 3) for v in combinations([d for d in dbs if d not in t], 2)),
    key=lambda tv: gap(tv[0], 0.25) + gap(tv[1], 0.17)
    + gap([d for d in dbs if d not in tv[0] + tv[1]], 0.58),
)
split = {"test": list(best[0]), "val": list(best[1]), "train": [d for d in dbs if d not in best[0] + best[1]]}
json.dump(split, open("split.json", "w"), indent=2)

print("\nsplit (check the difficulty mix looks roughly balanced):")
for name, names in split.items():
    qs = [e for e in examples if e["db_id"] in names]
    print(f"  {name:5} {len(qs):3} questions  {dict(Counter(e['difficulty'] for e in qs))}  {names}")
