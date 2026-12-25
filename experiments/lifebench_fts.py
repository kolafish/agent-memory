"""Offline evidence retrieval on the Chinese portion of LifeBench v2. See README.md."""

import argparse
import csv
import json
import re
import sqlite3
import sys
from collections import defaultdict
from contextlib import closing
from pathlib import Path


# Only index fields visible to the user. Never index labels, event IDs or derived summaries.
FIELDS = {
    "agent_chat": ("conversation",),
    "calendar": ("title", "description", "start_time", "end_time"),
    "call": ("contactName", "call_result"),
    "note": ("title", "content"),
    "photo": ("caption", "location", "faceRecognition", "imageTag", "ocrText"),
    "push": ("title", "content", "source"),
    "sms": ("contactName", "message_content"),
}


def strings(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if key not in ("action", "explain"):
                yield from strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from strings(child)
    elif isinstance(value, str):
        yield value


def grams(text, n):
    for word in re.findall(r"[^\W_]+", text.lower()):
        for i in range(len(word) - n + 1):
            yield word[i:i + n]


def records(user):
    for source, fields in FIELDS.items():
        path = user / "phone_data" / (source + ".json")
        for row in json.loads(path.read_text(encoding="utf-8")):
            if row["type"] != source:
                raise ValueError(f"Unexpected source in {path}")
            timestamp = row.get("datetime") or row["date"]
            text = " ".join(strings([timestamp, *(row.get(k) for k in fields)]))
            yield timestamp, (source, row["phone_id"]), text


def retrieve(db, question, n):
    terms = dict.fromkeys(grams(question, n))
    if not terms:
        return []
    match = " OR ".join(f'"{term}"' for term in terms)
    return [row[0] for row in db.execute(
        f"SELECT rowid FROM g{n} WHERE g{n} MATCH ? ORDER BY rank, rowid LIMIT 20",
        (match,),
    )]


def evaluate(user, db, stats):
    history = sorted(records(user))
    questions = json.loads((user / "QA_all" / "QA.json").read_text(encoding="utf-8"))
    for n in (2, 3):
        db.execute(f"CREATE VIRTUAL TABLE g{n} USING fts5(body)")
    seen = {}
    for q in sorted(questions, key=lambda q: q["ask_time"]):
        if "Unanswerable" in q["question_type"]:
            if q["evidence"]:
                raise ValueError("Unexpected evidence on abstention question")
            continue
        # Advance the index itself so future documents cannot change BM25 statistics.
        while len(seen) < len(history) and history[len(seen)][0][:10] <= q["ask_time"]:
            _, key, text = history[len(seen)]
            if key in seen:
                raise ValueError(f"Duplicate record in {user}: {key}")
            seen[key] = len(seen) + 1
            for n in (2, 3):
                db.execute(f"INSERT INTO g{n}(rowid, body) VALUES (?, ?)",
                           (seen[key], " ".join(grams(text, n))))
        gold = {seen[(e["type"], e["phone_id"])] for e in q["evidence"]}
        if not gold:
            raise ValueError("Missing gold evidence")
        results = {
            "recent": list(range(len(seen), max(0, len(seen) - 20), -1)),
            "bigram": retrieve(db, q["question"], 2),
            "trigram": retrieve(db, q["question"], 3),
        }
        for method, ids in results.items():
            for k in (5, 20):
                hits = len(gold.intersection(ids[:k]))
                for group in ("all", "gold<=5" if len(gold) <= 5 else "gold>5"):
                    stats[group, method, k].append((hits, len(gold)))
    return len(history), len(questions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="LifeBench life_bench_data/version2/data")
    args = parser.parse_args()
    users = sorted(path.parent.parent for path in args.data.glob("*/QA_all/QA.json"))
    if len(users) != 10:
        parser.error(f"Expected ten Chinese user directories, found {len(users)}")
    stats = defaultdict(list)
    rows = questions = 0
    for user in users:
        with closing(sqlite3.connect(":memory:")) as db:
            count, total = evaluate(user, db, stats)
            rows += count
            questions += total
    print(f"SQLite {sqlite3.sqlite_version}, {rows} records, {questions} questions", file=sys.stderr)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["group", "method", "k", "queries", "any_hit", "all_hit", "mean_recall"])
    for (group, method, k), pairs in sorted(stats.items()):
        any_hit = sum(h > 0 for h, size in pairs)
        all_hit = sum(h == size for h, size in pairs)
        recall = sum(h / size for h, size in pairs) / len(pairs)
        writer.writerow([group, method, k, len(pairs), any_hit, all_hit, f"{recall:.6f}"])


if __name__ == "__main__":
    main()
