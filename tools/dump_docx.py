"""Dump the generated Word file to a flat text log so the layout can be reviewed without Word."""
from __future__ import annotations

import sys
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out" / "docx-content.log"


def cell_text(text: str) -> str:
    return text.replace(chr(10), " ").strip()


def main() -> int:
    src = ROOT / "deliverables" / "value-proposition-tradeoff-v1.0.docx"
    doc = Document(str(src))
    lines: list[str] = []
    lines.append("FILE | " + src.relative_to(ROOT).as_posix())
    lines.append("SIZE | " + str(src.stat().st_size) + " bytes")
    lines.append("")
    p_index = 0
    t_index = 0
    for block in doc.element.body.iterchildren():
        tag = block.tag.rsplit("}", 1)[-1]
        if tag == "p":
            p_index += 1
            text = "".join(node.text or "" for node in block.iter() if node.tag.endswith("}t"))
            text = text.strip()
            if not text:
                continue
            style = ""
            for child in block.iter():
                if child.tag.endswith("}pStyle"):
                    style = child.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val") or ""
            lines.append("P" + str(p_index).zfill(3) + " [" + (style or "Normal") + "] " + text)
        elif tag == "tbl":
            t_index += 1
            lines.append("TABLE " + str(t_index))
            for row in block.iterchildren():
                if not row.tag.endswith("}tr"):
                    continue
                cells = []
                for cell in row.iterchildren():
                    if not cell.tag.endswith("}tc"):
                        continue
                    cells.append(cell_text("".join(n.text or "" for n in cell.iter() if n.tag.endswith("}t"))))
                lines.append("  | " + " | ".join(cells) + " |")
            lines.append("")
    OUT.write_text(chr(10).join(lines) + chr(10), encoding="utf-8")
    print("wrote " + OUT.relative_to(ROOT).as_posix() + " (" + str(len(lines)) + " lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
