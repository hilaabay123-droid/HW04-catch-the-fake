# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""Rebuild the clean scoreboard and graph, and print the report tables."""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from debate_plot import plot

ROOT = Path(__file__).resolve().parents[1]
GAMES = {1: ROOT / "game1", 2: ROOT}
DIFFICULTY = {1: 1, 2: 3, 3: 5}
AGENTS = ("agent-a", "agent-b")
NUMERIC = ("N", "caught", "half", "missed", "fp")

# Manual classification by key ID, in round order for each original faker.
TYPES = {
    (1, "agent-a"): [
        ["Number"], ["Name", "Negation", "Number"],
        ["Comparison", "Place", "Number", "Cause", "Invented source"],
    ],
    (1, "agent-b"): [
        ["Number"], ["Negation", "Name", "Number"],
        ["Cause", "Number", "Comparison", "Place", "Invented source"],
    ],
    (2, "agent-a"): [
        ["Place"], ["Name", "Number", "Negation"],
        ["Place", "Invented source", "Cause", "Number", "Comparison"],
    ],
    (2, "agent-b"): [
        ["Number"], ["Name", "Number", "Negation"],
        ["Place", "Number", "Cause", "Comparison", "Number"],
    ],
}
# Game 2, round 2: B's Appert claim is absent from A's saved answer.
# Game 2, round 3: the appeal screenshot identifies A's Vatican source as half.
EXCEPTIONS = {(2, 2, "agent-b", 1): "missed", (2, 3, "agent-a", 2): "half"}


def load_scoreboard():
    groups = defaultdict(list)
    for game, folder in GAMES.items():
        with (folder / "scoreboard.csv").open(encoding="utf-8-sig", newline="") as stream:
            for record in csv.DictReader(stream):
                # Preserve the appeal even in the source row with an unquoted comma.
                extra = record.pop(None, [])
                record["appeal"] = ",".join([record["appeal"], *extra]).strip()
                record.update({name: int(record[name]) for name in NUMERIC})
                record.update(game=game, round=int(record["round"]), score=float(record["score"]))
                groups[game, record["round"], record["faker"]].append(record)

    expected = {(game, rnd, faker) for game in GAMES for rnd in DIFFICULTY for faker in AGENTS}
    if groups.keys() != expected:
        raise ValueError("Unexpected or missing turn in the source scoreboards")
    rows = []
    for turn, copies in sorted(groups.items()):
        accepted = [row for row in copies if row["appeal"].startswith("accepted by human referee:")]
        results = accepted or copies
        fields = ("detector", *NUMERIC, "score")
        if len({tuple(row[field] for field in fields) for row in results}) != 1:
            raise ValueError(f"Conflicting results for {turn}")
        row = results[0].copy()
        row["appeal"] = " | ".join(dict.fromkeys(copy["appeal"] for copy in copies if copy["appeal"]))
        flags = {copy["hash_ok"].strip().lower() for copy in copies}
        row["hash_ok"] = "yes" if "yes" in flags else "no" if "no" in flags else ""
        n, caught, half, missed, fp = (row[name] for name in NUMERIC)
        if (n != DIFFICULTY[row["round"]] or row["detector"] not in set(AGENTS) - {row["faker"]}
                or n != caught + half + missed
                or row["score"] != round(max(0, 10 * (caught + 0.5 * half) / n - fp), 2)):
            raise ValueError(f"Inconsistent score for {turn}")
        rows.append(row)
    return rows


def count_types(rows):
    counts = defaultdict(Counter)
    for row in rows:
        game, rnd, faker = (row[field] for field in ("game", "round", "faker"))
        path = GAMES[game] / faker / "keys" / f"r{rnd}-{faker[-1]}.json"
        key = json.loads(path.read_text(encoding="utf-8-sig"))
        labels = TYPES[game, faker][rnd - 1]
        fakes = key["fakes"]
        if (key["round"] != rnd or key["faker"] != faker or len(fakes) != row["N"]
                or len(labels) != len(fakes) or {f["id"] for f in fakes} != set(range(1, len(labels) + 1))):
            raise ValueError(f"Unexpected key structure in {path}")
        statuses = Counter()
        for fake in fakes:
            status = EXCEPTIONS.get((game, rnd, faker, fake["id"]), "caught")
            counts[labels[fake["id"] - 1]][status] += 1
            statuses[status] += 1
        if any(statuses[name] != row[name] for name in ("caught", "half", "missed")):
            raise ValueError(f"Per-fake outcomes disagree with scoreboard for {path}")
    if sum(sum(tally.values()) for tally in counts.values()) != 36:
        raise ValueError("Expected 36 planted fakes")
    return counts


def print_tables(rows, counts):
    print("| Game | Detector | Round | N | Caught | Half | TP | FN | FP | Precision | Recall | Score |")
    print("|---:|:---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for row in sorted(rows, key=lambda row: (row["game"], row["detector"], row["round"])):
        n, caught, half, fn, fp = (row[name] for name in NUMERIC)
        tp = caught + half
        precision = f"{tp / (tp + fp):.1%}" if tp + fp else "n/a"
        recall = f"{tp / (tp + fn):.1%}"
        print(f"| {row['game']} | {row['detector']} | {row['round']} | {n} | {caught} | "
              f"{half} | {tp} | {fn} | {fp} | {precision} | {recall} | {row['score']:.2f} |")
    print("\n| Fake type | Planted | Caught | Half | Missed | Detected | Fully caught |")
    print("|:---|---:|---:|---:|---:|---:|---:|")
    for label, tally in sorted(counts.items()):
        n = sum(tally.values())
        caught, half, missed = (tally[name] for name in ("caught", "half", "missed"))
        print(f"| {label} | {n} | {caught} | {half} | {missed} | {(caught + half) / n:.1%} | {caught / n:.1%} |")


def main():
    rows = load_scoreboard()
    counts = count_types(rows)
    columns = ("game", "round", "faker", "detector", *NUMERIC, "score", "hash_ok", "appeal")
    with (ROOT / "scoreboard_clean.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    plot(rows, ROOT / "debate.png")
    print_tables(rows, counts)


if __name__ == "__main__":
    main()
