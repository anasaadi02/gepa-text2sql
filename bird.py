"""The harness: load BIRD Mini-Dev, run SQL safely, score results.

No AI in here. This file is the "exam room": it hands out questions,
runs queries and grades them the same way every time.
"""
import json
import sqlite3
import time
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"  # unzip the Mini-Dev package anywhere inside this folder


def load_examples(data_dir=DATA):
    """All 500 questions. Each is a dict with question, evidence, SQL, db_id, difficulty."""
    path = next(data_dir.rglob("mini_dev_sqlite.json"), None)
    if path is None:
        seen = [str(p.relative_to(data_dir)) for p in data_dir.rglob("*") if p.suffix in (".json", ".zip")]
        raise FileNotFoundError(f"No mini_dev_sqlite.json under {data_dir}. Found json/zip files: {seen[:15]}")
    unique = {}
    for e in json.loads(path.read_text(encoding="utf-8")):
        first = unique.setdefault(e["question_id"], e)  # Mini-Dev lists questions 137 and 138 twice
        if first["SQL"] != e["SQL"]:
            print(f"warning: duplicate question {e['question_id']} has different SQL, keeping the first")
    return list(unique.values())


@lru_cache(maxsize=None)
def db_path(db_id, data_dir=DATA):
    """Where the SQLite file for a database lives."""
    return next(data_dir.rglob(f"{db_id}.sqlite"))


def execute(path, sql, limit_s=10):
    """Run SQL read-only with a time limit. Returns (rows, error)."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)  # read-only: AI-written SQL can't delete data
    deadline = time.time() + limit_s
    con.set_progress_handler(lambda: time.time() > deadline, 10_000)  # aborts queries that never finish
    try:
        return con.execute(sql).fetchall(), None
    except Exception as e:
        return None, str(e)
    finally:
        con.close()


def is_correct(gold_rows, pred_rows):
    """Execution accuracy: same rows = correct.
    ponytail: set compare like BIRD's official eval, ignores row order and duplicates.
    """
    return pred_rows is not None and set(gold_rows) == set(pred_rows)


def schema_to_text(path):
    """The CREATE TABLE statements: what the AI will read to understand a database."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    rows = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND sql IS NOT NULL").fetchall()
    con.close()
    return "\n\n".join(r[0] for r in rows)


if __name__ == "__main__":  # self-check on a tiny fake database, no download needed
    import tempfile
    p = Path(tempfile.mkdtemp()) / "t.sqlite"
    con = sqlite3.connect(p)
    con.executescript("CREATE TABLE s(name TEXT, score INT); INSERT INTO s VALUES ('a',12),('b',17),('c',19);")
    con.close()
    gold, _ = execute(p, "SELECT name FROM s WHERE score > 15")
    assert is_correct(gold, execute(p, "SELECT name FROM s WHERE score >= 16")[0])  # different SQL, same answer
    assert not is_correct(gold, execute(p, "SELECT name FROM s")[0])
    assert execute(p, "SELECT nope FROM s")[1]  # error is reported, not raised
    assert execute(p, "DELETE FROM s")[1]  # read-only holds
    assert execute(p, "WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r) SELECT count(*) FROM r", limit_s=1)[1]
    assert "CREATE TABLE s" in schema_to_text(p)
    print("bird.py self-check passed")
