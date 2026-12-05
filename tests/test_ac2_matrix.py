"""AC 2: the trade-off table scores all four dimensions and carries a written reason."""
from __future__ import annotations

from dataclasses import replace

import pytest

from valueprop.scoring import build_matrix, dimension_scores, normalize_weights
from valueprop.validate import validate


def test_all_four_dimensions_scored_with_reason(data):
    constraints, absolutes, props, crit = data
    findings = validate(constraints, absolutes, props, crit)
    for f in findings:
        assert f.rule not in {"dimension_missing", "dimension_reason"}
    for p in props:
        assert set(p.scores) == {d.key for d in crit.dimensions}
        for sc in p.scores.values():
            assert sc.reason.strip()
            assert len(sc.subs) == 3


def test_missing_dimension_is_rejected(data):
    constraints, absolutes, props, crit = data
    stripped = {k: v for k, v in props[0].scores.items() if k != "provability"}
    broken = [replace(props[0], scores=stripped)] + list(props[1:])
    findings = validate(constraints, absolutes, broken, crit)
    assert [f for f in findings if f.rule == "dimension_missing" and f.expected == "provability"]


def test_blank_reason_is_rejected(data):
    constraints, absolutes, props, crit = data
    dims = dict(props[2].scores)
    dims["impact"] = replace(dims["impact"], reason="   ")
    broken = [props[0], props[1], replace(props[2], scores=dims)]
    findings = validate(constraints, absolutes, broken, crit)
    assert [f for f in findings if f.rule == "dimension_reason" and f.subject == "C/impact"]


@pytest.mark.parametrize("bad_score", [0, 6, -1, 9])
def test_out_of_range_score_is_rejected(data, bad_score):
    constraints, absolutes, props, crit = data
    dims = dict(props[1].scores)
    subs = list(dims["deliverability"].subs)
    subs[0] = replace(subs[0], score=bad_score)
    dims["deliverability"] = replace(dims["deliverability"], subs=tuple(subs))
    broken = [props[0], replace(props[1], scores=dims), props[2]]
    findings = validate(constraints, absolutes, broken, crit)
    assert [f for f in findings if f.rule == "score_range"]


def test_dimension_score_is_mean_of_three_subs(data):
    _, _, props, crit = data
    for p in props:
        dims = dimension_scores(p, crit)
        for key, value in dims.items():
            subs = p.scores[key].subs
            expected = round(sum(s.score for s in subs) / 3, 4)
            assert value == expected


def test_weights_normalize_to_one(data):
    _, _, _, crit = data
    w = normalize_weights({d.key: d.weight for d in crit.dimensions})
    assert round(sum(w.values()), 9) == 1.0


def test_total_equals_weighted_sum_of_dimensions(data):
    _, _, props, crit = data
    rows = build_matrix(props, crit)
    w = normalize_weights({d.key: d.weight for d in crit.dimensions})
    for r in rows:
        expected = round(sum(r.dims[d.key] * w[d.key] for d in crit.dimensions), 4)
        assert r.total == expected


def test_ranking_is_strictly_ordered(data):
    _, _, props, crit = data
    rows = sorted(build_matrix(props, crit), key=lambda r: r.rank)
    assert [r.rank for r in rows] == [1, 2, 3]
    assert rows[0].total > rows[1].total > rows[2].total


def test_reason_min_length_is_enforced(data):
    constraints, absolutes, props, crit = data
    dims = dict(props[0].scores)
    dims["impact"] = replace(dims["impact"], reason="短")
    broken = [replace(props[0], scores=dims)] + list(props[1:])
    findings = validate(constraints, absolutes, broken, crit)
    assert [f for f in findings if f.rule == "dimension_reason" and f.subject == "A/impact"]
