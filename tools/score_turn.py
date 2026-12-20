# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "sentence-transformers",
#     "rapidfuzz",
# ]
# ///
"""Score one detector turn of "Catch the fake".

Usage:
    uv run tools/score_turn.py KEY.json ANSWER.json

KEY.json    {"round": R, "faker": "agent-a", "topic": "...",
             "fakes": [{"id": 1, "fake": "<fake sentence as written>",
                        "truth": "<the same sentence, corrected>"}, ...]}
ANSWER.json [{"claim": "<sentence the detector thinks is fake>",
              "correction": "<that sentence, corrected>"}, ...]

A claim matches a fake when cosine(claim, fake) >= 0.75 (each fake and each
claim is used at most once, best pairs first). A matched fake is "caught" when
cosine(correction, truth) >= 0.80, else "half". Unmatched fakes are "missed";
unmatched claims are false accusations (FP).
score = max(0, 10 * (caught + 0.5 * half) / N - FP)
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge_tools import cosine_sim  # noqa: E402

CLAIM_MIN = 0.75
CORRECTION_MIN = 0.80


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def match(fakes: list, answers: list) -> dict:
    """Greedy one-to-one matching of claims to fakes by cosine similarity."""
    pairs = []
    for i, f in enumerate(fakes):
        for j, a in enumerate(answers):
            sim = cosine_sim(a.get("claim", ""), f["fake"])
            if sim >= CLAIM_MIN:
                pairs.append((sim, i, j))
    pairs.sort(reverse=True)
    used_f, used_a, result = set(), set(), {}
    for sim, i, j in pairs:
        if i in used_f or j in used_a:
            continue
        used_f.add(i)
        used_a.add(j)
        result[i] = (j, sim)
    return result


def score_turn(key: dict, answers: list) -> dict:
    fakes = key["fakes"]
    n = len(fakes)
    if n == 0:
        raise ValueError("key has no fakes")
    matched = match(fakes, answers)
    per_fake, caught, half = [], 0, 0
    for i, f in enumerate(fakes):
        entry = {"id": f.get("id", i + 1), "fake": f["fake"], "truth": f["truth"]}
        if i not in matched:
            entry.update(status="missed")
        else:
            j, sim = matched[i]
            corr = (answers[j].get("correction") or "").strip()
            csim = cosine_sim(corr, f["truth"]) if corr else 0.0
            ok = csim >= CORRECTION_MIN
            caught += ok
            half += not ok
            entry.update(status="caught" if ok else "half", claim=answers[j]["claim"],
                         claim_sim=round(sim, 4), correction=corr,
                         correction_sim=round(csim, 4))
        per_fake.append(entry)
    used = {j for j, _ in matched.values()}
    fps = [a.get("claim", "") for j, a in enumerate(answers) if j not in used]
    raw = 10 * (caught + 0.5 * half) / n - len(fps)
    return {
        "round": key.get("round"), "faker": key.get("faker"),
        "N": n, "caught": caught, "half": half,
        "missed": n - caught - half, "fp": len(fps),
        "score": round(max(0.0, raw), 2),
        "fakes": per_fake, "false_accusations": fps,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Score a detector's answer against the key.")
    p.add_argument("key", type=Path)
    p.add_argument("answer", type=Path)
    args = p.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    key, answers = load_json(args.key), load_json(args.answer)
    if not isinstance(answers, list):
        print("error: ANSWER.json must be a JSON list", file=sys.stderr)
        return 2
    s = score_turn(key, answers)
    for f in s["fakes"]:
        print(f"[{f['status']:>6}] fake #{f['id']}: {f['fake']}")
        if f["status"] != "missed":
            print(f"         claim~fake={f['claim_sim']}  correction~truth={f['correction_sim']}")
    for c in s["false_accusations"]:
        print(f"[    FP] {c}")
    print(f"\ncaught={s['caught']} half={s['half']} missed={s['missed']} "
          f"fp={s['fp']} N={s['N']}  ->  SCORE {s['score']} / 10\n")
    print(json.dumps(s, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
