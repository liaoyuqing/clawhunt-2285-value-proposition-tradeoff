"""Scan the whole repository for the hygiene red lines, including non-source files."""
from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RULES: list[tuple[str, re.Pattern[str]]] = [
    ("platform_key_prefix", re.compile(r"cph_")),
    ("bearer_header", re.compile(r"Bearer\s", re.IGNORECASE)),
    ("loopback_name", re.compile(r"localhost", re.IGNORECASE)),
    ("loopback_ip", re.compile(r"127\.0\.0\.1")),
    ("drive_letter_path", re.compile(r"(?<![A-Za-z])[A-Za-z]:\\")),
    ("long_hex", re.compile(r"\b[0-9a-f]{40}\b")),
    ("placeholder_word", re.compile(r"(占位|待补充|xxx|TODO)", re.IGNORECASE)),
]

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache"}
SKIP_SUFFIX = {".pyc"}


def iter_text(node: Path) -> str:
    if node.suffix.lower() in {".docx", ".xlsx", ".pptx"}:
        parts: list[str] = []
        with zipfile.ZipFile(node) as zf:
            for name in zf.namelist():
                if name.endswith(".xml") or name.endswith(".rels"):
                    parts.append(zf.read(name).decode("utf-8", "ignore"))
        return chr(10).join(parts)
    try:
        return node.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return node.read_bytes().decode("latin-1", "ignore")


def main() -> int:
    hits: list[str] = []
    scanned = 0
    for path in sorted(ROOT.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.suffix.lower() in SKIP_SUFFIX:
            continue
        if path.name == Path(__file__).name:
            continue
        scanned += 1
        text = iter_text(path)
        for rule, pattern in RULES:
            for m in pattern.finditer(text):
                line = text.count(chr(10), 0, m.start()) + 1
                snippet = text[max(0, m.start() - 12): m.start() + 12].replace(chr(10), " ")
                hits.append(
                    str(path.relative_to(ROOT).as_posix()) + " | " + str(line) + " | " + rule + " | " + snippet
                )
    print("scanned files: " + str(scanned))
    for h in hits:
        print("HIT | " + h)
    print("RESULT | " + ("CLEAN" if not hits else "DIRTY " + str(len(hits))))
    return 0 if not hits else 1


if __name__ == "__main__":
    sys.exit(main())
