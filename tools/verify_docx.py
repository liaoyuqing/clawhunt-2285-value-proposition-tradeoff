"""Re-open the generated Word file and assert its structure."""
from __future__ import annotations

import sys
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    docx_path = ROOT / "deliverables" / "value-proposition-tradeoff-v1.0.docx"
    if not docx_path.exists():
        print("missing " + str(docx_path))
        return 1
    doc = Document(str(docx_path))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    tables = doc.tables
    blob = chr(10).join(paragraphs)

    checks: list[tuple[str, bool, str]] = []
    checks.append(("paragraphs", len(paragraphs) >= 60, str(len(paragraphs))))
    checks.append(("tables", len(tables) >= 8, str(len(tables))))
    checks.append(("has_A_section", "A · 找到合作伙伴" in blob, "A section"))
    checks.append(("has_B_section", "B · 被信任与被看见" in blob, "B section"))
    checks.append(("has_C_section", "C · 在这里完成成交" in blob, "C section"))
    checks.append(("has_headline_A", "在这里找到下一家合作伙伴" in blob, "A headline"))
    checks.append(("has_matrix", "取舍分析表" in blob, "matrix heading"))
    checks.append(("has_sensitivity", "敏感性分析" in blob, "sensitivity heading"))
    checks.append(("has_recommendation", "推荐" in blob, "recommendation heading"))

    dim_tables = 0
    for t in tables:
        header = [c.text.strip() for c in t.rows[0].cells]
        if header[:1] == ["备选"] and "维度分" in header:
            dim_tables += 1
    checks.append(("dimension_tables", dim_tables == 4, str(dim_tables)))

    matrix = None
    for t in tables:
        header = [c.text.strip() for c in t.rows[0].cells]
        if header[:1] == ["备选"] and "加权总分" in header:
            matrix = t
    if matrix is None:
        checks.append(("matrix_table", False, "not found"))
    else:
        rows = [[c.text.strip() for c in r.cells] for r in matrix.rows[1:]]
        checks.append(("matrix_rows", len(rows) == 3, str(len(rows))))
        totals = [float(r[-2]) for r in rows]
        checks.append(("matrix_descending", totals[0] > totals[1] > totals[2], ",".join(str(x) for x in totals)))
        ranks = [r[-1] for r in rows]
        checks.append(("matrix_ranks", ranks == ["1", "2", "3"], ",".join(ranks)))

    ok = True
    for name, passed, detail in checks:
        print(("PASS" if passed else "FAIL") + " | " + name + " | " + detail)
        ok = ok and passed
    print("RESULT | " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
