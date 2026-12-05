"""AC 1: every proposition has a headline within 20 code points and exactly three supports."""
from __future__ import annotations

from dataclasses import replace

from valueprop.validate import validate


def test_three_propositions_present(data):
    _, _, props, _ = data
    assert [p.id for p in props] == ["A", "B", "C"]


def test_each_headline_within_limit(data):
    constraints, _, props, crit = data
    findings = validate(constraints, [], props, crit)
    assert len(props) == 3
    for p in props:
        assert len(p.headline) <= constraints.headline_max_codepoints
    assert [f for f in findings if f.rule == "headline_length"] == []


def test_each_has_exactly_three_supports(data):
    _, _, props, _ = data
    for p in props:
        assert len(p.supports) == 3


def test_supports_have_distinct_evidence_ids(data):
    _, _, props, _ = data
    for p in props:
        ids = [s.evidence for s in p.supports]
        assert len(set(ids)) == 3


def test_headline_over_20_codepoints_is_rejected(data):
    constraints, absolutes, props, crit = data
    long_headline = "在" * 21
    broken = [replace(props[0], headline=long_headline)] + list(props[1:])
    findings = validate(constraints, absolutes, broken, crit)
    assert [f for f in findings if f.rule == "headline_length" and f.subject == "A"]
    assert next(f.observed for f in findings if f.rule == "headline_length") == "21"


def test_headline_at_limit_is_accepted(data):
    constraints, absolutes, props, crit = data
    exact = "在" * 20
    ok = [replace(props[0], headline=exact)] + list(props[1:])
    findings = validate(constraints, absolutes, ok, crit)
    assert [f for f in findings if f.rule == "headline_length"] == []


def test_two_supports_is_rejected(data):
    constraints, absolutes, props, crit = data
    broken = [replace(props[1], supports=props[1].supports[:2])] + [props[0], props[2]]
    findings = validate(constraints, absolutes, broken, crit)
    hits = [f for f in findings if f.rule == "supports_count"]
    assert hits and hits[0].observed == "2"


def test_duplicate_headlines_are_rejected(data):
    constraints, absolutes, props, crit = data
    dup = [props[0], replace(props[1], headline=props[0].headline), props[2]]
    findings = validate(constraints, absolutes, dup, crit)
    assert [f for f in findings if f.rule == "headline_distinct"]
