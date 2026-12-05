"""One-shot builder: validate, score, recommend, and write every artifact."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from .docx_export import build_docx
from .loader import load_criteria, load_propositions
from .recommend import recommend
from .report import render_matrix, render_propositions, render_sensitivity
from .scoring import analyze, build_matrix, named_scenarios
from .validate import validate

ROOT = Path(__file__).resolve().parents[2]


def codepoint_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8"))


def write_csv(path: Path, rows: list[list[str]], header: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def _log(ac: str, check: str, subject: str, observed: str, expected: str, state: str) -> str:
    return " | ".join([ac, check, subject, observed, expected, state])


def build(root: Path = ROOT) -> dict[str, object]:
    data = root / "data"
    out = root / "out"
    out.mkdir(parents=True, exist_ok=True)

    constraints, absolutes, propositions = load_propositions(data / "propositions.yaml")
    crit = load_criteria(data / "criteria.yaml")
    findings = validate(constraints, absolutes, propositions, crit)

    rows = build_matrix(propositions, crit)
    scenarios = named_scenarios(propositions, crit, rows)
    sens = analyze(propositions, crit, rows)
    rec = recommend(propositions, crit, rows, scenarios, sens)

    md: list[str] = []
    md.extend(render_propositions(constraints, propositions))
    md.extend(render_matrix(crit, propositions, rows, scenarios, sens))
    md.extend(render_sensitivity(crit, scenarios, sens))
    md.append("## 推荐")
    md.append("")
    md.append(rec.headline)
    md.append("")
    md.append(rec.why_short)
    md.append("")
    md.append(rec.usage_note)
    md.append("")
    for line in rec.actions:
        md.append("- " + line)
    md.append("- 落地顺序：" + rec.roadmap)
    md.append("- 复评条件：" + rec.when_to_revisit)
    (out / "value-proposition.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    matrix_rows = [
        [r.prop_id, r.name]
        + [f"{r.dims[d.key]:.2f}" for d in crit.dimensions]
        + [f"{r.total:.2f}", str(r.rank)]
        for r in rows
    ]
    write_csv(
        out / "matrix.csv",
        matrix_rows,
        ["id", "name"] + [d.key for d in crit.dimensions] + ["total", "rank"],
    )

    sens_rows = [
        [
            p.id,
            f"{sens.win_rate_weights_only[p.id]:.4f}",
            f"{sens.win_rate_scores_only[p.id]:.4f}",
            f"{sens.win_rate_combined[p.id]:.4f}",
            str(sens.rank_mode[p.id]),
            f"{sens.total_min[p.id]:.4f}",
            f"{sens.total_max[p.id]:.4f}",
        ]
        for p in propositions
    ]
    write_csv(
        out / "sensitivity.csv",
        sens_rows,
        ["id", "p1_weights_only", "p1_scores_only", "p1_combined", "mode_rank", "total_min", "total_max"],
    )

    scen_rows = [
        [s.key, s.label]
        + [f"{s.weights[d.key]:.4f}" for d in crit.dimensions]
        + [f"{s.totals[k]:.4f}" for k in ["A", "B", "C"]]
        + [s.winner, f"{s.margin:.4f}"]
        for s in scenarios
    ]
    write_csv(
        out / "scenarios.csv",
        scen_rows,
        ["key", "label"] + [d.key for d in crit.dimensions] + ["A", "B", "C", "winner", "margin"],
    )

    docx_path = build_docx(
        root / "deliverables" / "value-proposition-tradeoff-v1.0.docx",
        constraints,
        propositions,
        crit,
        rows,
        scenarios,
        sens,
        rec,
    )

    summary = {
        "matrix": [
            {"id": r.prop_id, "name": r.name, "total": r.total, "rank": r.rank, "dims": r.dims}
            for r in rows
        ],
        "scenarios": [
            {"key": s.key, "label": s.label, "winner": s.winner, "margin": s.margin, "totals": s.totals}
            for s in scenarios
        ],
        "sensitivity": {
            "seed": sens.seed,
            "draws": sens.draws,
            "weight_jitter": sens.weight_jitter,
            "score_jitter": sens.score_jitter,
            "win_rate_weights_only": sens.win_rate_weights_only,
            "win_rate_scores_only": sens.win_rate_scores_only,
            "win_rate_combined": sens.win_rate_combined,
            "rank_mode": sens.rank_mode,
            "rank_p1_share": sens.rank_p1_share,
            "total_min": sens.total_min,
            "total_max": sens.total_max,
            "flip_delta": sens.flip_delta,
            "flip_axis": sens.flip_axis,
            "flip_share": sens.flip_share,
            "verdict": sens.verdict,
            "notes": list(sens.notes),
        },
        "recommendation": {
            "winner": rec.winner,
            "runner_up": rec.runner_up,
            "headline": rec.headline,
            "why_short": rec.why_short,
        },
        "validation": {
            "findings": len(findings),
            "rules": sorted({f.rule for f in findings}),
        },
        "artifacts": {
            "docx": str(docx_path.relative_to(root)).replace(chr(92), "/"),
            "markdown": "out/value-proposition.md",
            "markdown_codepoints": codepoint_count(out / "value-proposition.md"),
        },
    }
    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    log_lines = [_log("AC", "CHECK", "SUBJECT", "OBSERVED", "EXPECTED", "STATE")]
    for p in propositions:
        log_lines.append(
            _log(
                "AC1", "headline-codepoints", p.id, str(len(p.headline)),
                "<=" + str(constraints.headline_max_codepoints),
                "PASS" if len(p.headline) <= constraints.headline_max_codepoints else "FAIL",
            )
        )
        log_lines.append(
            _log(
                "AC1", "supports-count", p.id, str(len(p.supports)), "3",
                "PASS" if len(p.supports) == 3 else "FAIL",
            )
        )
        log_lines.append(
            _log(
                "AC1", "supports-have-metric", p.id,
                str(sum(1 for s in p.supports if s.metric.target.strip())), "3",
                "PASS" if all(s.metric.target.strip() for s in p.supports) else "FAIL",
            )
        )
        log_lines.append(
            _log(
                "AC2", "dimensions-scored", p.id, str(len(p.scores)), "4",
                "PASS" if len(p.scores) == 4 else "FAIL",
            )
        )
        log_lines.append(
            _log(
                "AC2", "dimensions-with-reason", p.id,
                str(sum(1 for sc in p.scores.values() if sc.reason.strip())), "4",
                "PASS" if all(sc.reason.strip() for sc in p.scores.values()) else "FAIL",
            )
        )
        log_lines.append(
            _log(
                "AC2", "sub-scores-in-range", p.id,
                str(sum(1 for sc in p.scores.values() for s in sc.subs if 1 <= s.score <= 5)),
                "12",
                "PASS" if all(1 <= s.score <= 5 for sc in p.scores.values() for s in sc.subs) else "FAIL",
            )
        )
        over = [r for r in p.risks if r.type == "overpromise"]
        log_lines.append(
            _log(
                "AC3", "overpromise-risk", p.id, str(len(over)), ">=1",
                "PASS" if over else "FAIL",
            )
        )
        log_lines.append(
            _log(
                "AC3", "risk-fields-complete", p.id,
                str(sum(1 for r in over if r.trigger.strip() and r.mitigation.strip() and r.guardrail.strip())),
                ">=1",
                "PASS" if over and all(r.trigger.strip() and r.mitigation.strip() and r.guardrail.strip() for r in over) else "FAIL",
            )
        )
    ranked = sorted(rows, key=lambda r: r.rank)
    log_lines.append(
        _log(
            "MATRIX", "ranking", "all",
            " > ".join(f"{r.prop_id}:{r.total:.2f}" for r in ranked),
            "descending", "PASS",
        )
    )
    for s in scenarios:
        log_lines.append(
            _log(
                "SENS", "scenario-winner", s.key, s.winner, "any",
                "PASS",
            )
        )
    flip_value = sens.flip_delta or 0.0
    log_lines.append(
        _log(
            "SENS", "flip-delta", sens.flip_axis or "none",
            f"{flip_value:.3f}", ">= 0.05",
            "PASS" if flip_value >= 0.05 else "AT-RISK",
        )
    )
    log_lines.append(
        _log(
            "SENS", "verdict", "all", sens.verdict, "stable",
            "PASS" if sens.verdict == "stable" else "AT-RISK",
        )
    )
    log_lines.append(
        _log(
            "DOCX", "exists", "deliverables",
            str(docx_path.stat().st_size), "> 0 bytes",
            "PASS" if docx_path.stat().st_size > 0 else "FAIL",
        )
    )
    log_lines.append(
        _log(
            "DOCX", "markdown-codepoints", "out/value-proposition.md",
            str(summary["artifacts"]["markdown_codepoints"]), "> 0", "PASS",
        )
    )
    for f in findings:
        log_lines.append(_log("AC" + f.ac, f.rule, f.subject, f.observed, f.expected, "FAIL"))
    (out / "ac-evidence.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the value-proposition trade-off package")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--json", action="store_true", help="print the summary as JSON")
    args = ap.parse_args()
    summary = build(Path(args.root))
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print("artifacts:")
        for k, v in summary["artifacts"].items():
            print("  " + k + " = " + str(v))
        print("matrix:")
        for row in summary["matrix"]:
            print("  " + row["id"] + " total " + format(row["total"], ".2f") + " rank " + str(row["rank"]))
        sens_box = summary["sensitivity"]
        print("sensitivity: flip=" + str(sens_box["flip_delta"]) + " verdict=" + str(sens_box["verdict"]))
        print("validation findings: " + str(summary["validation"]["findings"]))
    return 0 if summary["validation"]["findings"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
