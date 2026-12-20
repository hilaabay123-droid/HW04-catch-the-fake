"""Print the SHA-256 hash of a file (used to commit to a key before the text is sent).

Usage:
    python tools/keyhash.py FILE                -> prints the hex digest
    python tools/keyhash.py FILE --check HASH   -> prints OK / MISMATCH, exit 0 / 1
"""
import argparse
import hashlib
import sys
from pathlib import Path


def sha256_file(path: Path) -> str:
    """SHA-256 of the raw file bytes (no newline or encoding normalisation)."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="SHA-256 of a file.")
    p.add_argument("file", type=Path)
    p.add_argument("--check", metavar="HASH", help="compare with a hash received earlier")
    args = p.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    if not args.file.is_file():
        print(f"error: no such file: {args.file}", file=sys.stderr)
        return 2
    digest = sha256_file(args.file)
    if args.check is None:
        print(digest)
        return 0
    ok = digest == args.check.strip().lower()
    print("OK" if ok else f"MISMATCH (file={digest}, sent={args.check.strip()})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
