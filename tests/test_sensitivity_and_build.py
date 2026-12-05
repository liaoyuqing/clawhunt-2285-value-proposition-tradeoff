"""Sensitivity analysis and end-to-end build behaviour."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from valueprop.build import build
from valueprop.recommend import recommend
from valueprop.scoring import analyze, build_matrix, flip_analysis, named_scenarios


def test_sensitivity_is_reproducible(data):
    _, _, props, crit = data
    rows = build_matrix(props, crit)
    a = analyze(props, crit, rows)
    b = analyze(props, crit, rows)
    assert a.win_rate_combined == b.win_rate_combined
    assert a.flip_delta == b.flip_delta
    assert a.total_min == b.total_min


def test_win_rates_sum_to_one(data):
    _, _, props, crit = data
    rows = build_matrix(props, crit)
    s = analyze(props, crit, rows)
    total = sum(s.win_rate_combined.values())
    assert round(total, 6) == 1.0


def _margin_at(rows, crit, winner, rival, src, dst, delta):
    w = {d.key: d.weight for d in crit.dimensions}
    w[src] -= delta
    w[dst] += delta
    win = next(r for r in rows if r.prop_id == winner)
    run = next(r for r in rows if r.prop_id == rival)
    return sum(win.dims[k] * w[k] for k in w) - sum(run.dims[k] * w[k] for k in w)


def test_flip_delta_lands_on_the_break_even_point(data):
    _, _, props, crit = data
    rows = build_matrix(props, crit)
    s = analyze(props, crit, rows)
    assert s.flip_delta is not None
    src, dst = str(s.flip_axis).split("->")
    gap = _margin_at(rows, crit, s.base_winner, s.nearest_rival, src, dst, s.flip_delta)
    # The reported delta is rounded to four decimals, so the residual is bounded by that step.
    assert abs(gap) < 1e-4
    # One reporting step further the runner-up is strictly ahead: the reported delta is minimal.
    assert _margin_at(rows, crit, s.base_winner, s.nearest_rival, src, dst, s.flip_delta) <= 0
    assert _margin_at(rows, crit, s.base_winner, s.nearest_rival, src, dst, s.flip_delta + 0.001) < 0


def test_flip_analysis_returns_none_when_weights_cannot_flip(data):
    _, _, props, crit = data
    rows = build_matrix(props, crit)
    winner, rival = rows[0].prop_id, rows[1].prop_id
    same = {r.prop_id: r for r in rows}
    twin = replace(same[rival], prop_id="Z", total=same[rival].total, dims=dict(same[rival].dims))
    delta, axis, share = flip_analysis([same[winner], twin], ["impact"], {"impact": 0.5}, winner, "Z", 0.01)
    assert (delta, axis, share) == (None, None, None)


def test_all_named_scenarios_keep_the_same_winner(data):
    _, _, props, crit = data
    rows = build_matrix(props, crit)
    scen = named_scenarios(props, crit, rows)
    assert [s.winner for s in scen] == ["A"] * len(scen)
    assert scen[0].key == "base"


def test_equal_weight_scenario_differs_from_base(data):
    _, _, props, crit = data
    rows = build_matrix(props, crit)
    scen = {s.key: s for s in named_scenarios(props, crit, rows)}
    assert scen["equal"].totals != scen["base"].totals


def test_recommendation_follows_the_matrix(data):
    _, _, props, crit = data
    rows = build_matrix(props, crit)
    scen = named_scenarios(props, crit, rows)
    s = analyze(props, crit, rows)
    rec = recommend(props, crit, rows, scen, s)
    assert rec.winner == rows[0].prop_id
    assert rec.runner_up == rows[1].prop_id
    assert rec.winner in rec.headline


def test_build_writes_all_artifacts(sandbox: Path):
    summary = build(sandbox)
    assert (sandbox / "out" / "value-proposition.md").exists()
    assert (sandbox / "out" / "matrix.csv").exists()
    assert (sandbox / "out" / "sensitivity.csv").exists()
    assert (sandbox / "out" / "scenarios.csv").exists()
    assert (sandbox / "out" / "summary.json").exists()
    docx = sandbox / "deliverables" / "value-proposition-tradeoff-v1.0.docx"
    assert docx.exists() and docx.stat().st_size > 8000
    assert summary["validation"]["findings"] == 0


def test_build_markdown_contains_every_section(sandbox: Path):
    build(sandbox)
    text = (sandbox / "out" / "value-proposition.md").read_text(encoding="utf-8")
    for needle in ["## A ·", "## B ·", "## C ·", "## 取舍分析表", "## 敏感性分析", "## 推荐"]:
        assert needle in text
    assert len(text) > 4000


def test_summary_json_matches_matrix(data, sandbox: Path):
    _, _, props, crit = data
    summary = build(sandbox)
    rows = build_matrix(props, crit)
    got = {r["id"]: r["total"] for r in summary["matrix"]}
    want = {r.prop_id: r.total for r in rows}
    assert got == want
    reloaded = json.loads((sandbox / "out" / "summary.json").read_text(encoding="utf-8"))
    assert reloaded["recommendation"]["winner"] == rows[0].prop_id


def test_evidence_log_has_pass_lines_for_each_ac(sandbox: Path):
    build(sandbox)
    log = (sandbox / "out" / "ac-evidence.log").read_text(encoding="utf-8")
    assert "AC1 | headline-codepoints | A |" in log
    assert "AC2 | dimensions-scored | B | 4 | 4 | PASS" in log
    assert "AC3 | overpromise-risk | C | 1 | >=1 | PASS" in log
    assert "FAIL" not in log
