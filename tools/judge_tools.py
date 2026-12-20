# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "sentence-transformers",
#     "rapidfuzz",
# ]
# ///
"""Similarity measures for comparing a translation with its original.

Usage:
    uv run judge_tools.py FILE_A FILE_B   -> JSON {levenshtein_sim, cosine_sim, cosine_dist}
    uv run judge_tools.py --selftest      -> table for built-in sentence pairs
"""
import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path

from rapidfuzz.distance import Levenshtein

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def levenshtein_sim(a: str, b: str) -> float:
    """1 - edit distance / length of the longer string (1.0 = identical)."""
    longest = max(len(a), len(b))
    if longest == 0:
        return 1.0
    return 1.0 - Levenshtein.distance(a, b) / longest


@lru_cache(maxsize=1)
def _model():
    # Imported here so that levenshtein_sim works without loading torch.
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def cosine_sim(a: str, b: str) -> float:
    """Dot product of the two normalized sentence embeddings (1.0 = same meaning)."""
    emb = _model().encode([a, b], normalize_embeddings=True)
    return float(emb[0] @ emb[1])


def cosine_dist(a: str, b: str) -> float:
    return 1.0 - cosine_sim(a, b)


def compare(a: str, b: str) -> dict:
    cs = cosine_sim(a, b)
    return {
        "levenshtein_sim": round(levenshtein_sim(a, b), 4),
        "cosine_sim": round(cs, 4),
        "cosine_dist": round(1.0 - cs, 4),
    }


ORIG = "Dr. Cohen did not approve the budget for 2025, because the report arrived late."
R1 = "Dr. Cohen did not approve the 2025 budget because the report came late."
R3 = "Dr. Kahn approved the budget for 2025, although the report arrived late."

SELFTEST_PAIRS = [
    ("ORIG", "ORIG", ORIG, ORIG),
    ("ORIG", "R1", ORIG, R1),
    ("ORIG", "R3", ORIG, R3),
    ("R1", "R3", R1, R3),
]


def selftest() -> None:
    header = f"{'pair':<12} {'levenshtein_sim':>15} {'cosine_sim':>11} {'cosine_dist':>12}"
    print(header)
    print("-" * len(header))
    for name_a, name_b, a, b in SELFTEST_PAIRS:
        r = compare(a, b)
        print(
            f"{name_a + ' vs ' + name_b:<12} {r['levenshtein_sim']:>15.4f}"
            f" {r['cosine_sim']:>11.4f} {r['cosine_dist']:>12.4f}"
        )
    print()
    for name, text in (("ORIG", ORIG), ("R1", R1), ("R3", R3)):
        print(f"{name}: {text}")


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description="Compare two texts: Levenshtein and embedding cosine.")
    p.add_argument("file_a", nargs="?", type=Path)
    p.add_argument("file_b", nargs="?", type=Path)
    p.add_argument("--selftest", action="store_true", help="run the built-in sentence pairs")
    args = p.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    if args.selftest:
        selftest()
        return
    if not (args.file_a and args.file_b):
        p.error("give FILE_A and FILE_B, or --selftest")

    # Trailing newlines/spaces are stripped so they don't count as edits.
    a = args.file_a.read_text(encoding="utf-8").strip()
    b = args.file_b.read_text(encoding="utf-8").strip()
    print(json.dumps(compare(a, b), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
