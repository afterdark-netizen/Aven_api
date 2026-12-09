"""Audit a UTF-8 AVEN training corpus before spending GPU time on it."""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path


def audit_text(text: str) -> dict:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    normalized = [re.sub(r"\\s+", " ", line).casefold() for line in lines]
    counts = Counter(normalized)
    duplicates = sum(count - 1 for count in counts.values() if count > 1)
    control_chars = sum(
        1 for char in text
        if ord(char) < 32 and char not in "\\n\\r\\t"
    )
    return {
        "characters": len(text),
        "words_approx": len(text.split()),
        "lines_nonempty": len(lines),
        "unique_characters": len(set(text)),
        "duplicate_nonempty_lines": duplicates,
        "control_characters": control_chars,
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "has_validation_room": len(text) >= 1500,
    }


def main():
    parser = argparse.ArgumentParser(description="Audit an AVEN UTF-8 training corpus.")
    parser.add_argument("--data", required=True, help="Path to a UTF-8 text corpus")
    parser.add_argument("--min-characters", type=int, default=1500)
    args = parser.parse_args()

    path = Path(args.data)
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise SystemExit(f"Corpus must be valid UTF-8: {exc}") from exc

    report = audit_text(text)
    report["file"] = str(path)
    print(json.dumps(report, indent=2, ensure_ascii=False))

    problems = []
    if report["characters"] < args.min_characters:
        problems.append(f"needs at least {args.min_characters} characters")
    if report["control_characters"]:
        problems.append("contains unexpected control characters")
    if not report["words_approx"]:
        problems.append("is empty")
    if problems:
        raise SystemExit("Corpus audit failed: " + "; ".join(problems))
    print("Corpus audit passed. Review source permissions and duplicate lines manually.")


if __name__ == "__main__":
    main()
