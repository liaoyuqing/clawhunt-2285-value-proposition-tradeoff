"""AC 3: every proposition names an over-promise risk with a trigger and a guardrail."""
from __future__ import annotations

from dataclasses import replace

from valueprop.validate import validate


def test_every_proposition_has_overpromise_risk(data):
    constraints, absolutes, props, crit = data
    for p in props:
        over = [r for r in p.risks if r.type == "overpromise"]
        assert len(over) >= 1
        assert over[0].statement.strip()
        assert over[0].trigger.strip()
        assert over[0].mitigation.strip()
        assert over[0].guardrail.strip()
    findings = validate(constraints, absolutes, props, crit)
    assert [f for f in findings if f.rule == "risk_overpromise"] == []


def test_missing_risk_is_rejected(data):
    constraints, absolutes, props, crit = data
    broken = [replace(props[2], risks=())] + list(props[:2])
    findings = validate(constraints, absolutes, broken, crit)
    assert [f for f in findings if f.rule == "risk_overpromise" and f.subject == "C"]


def test_empty_guardrail_is_rejected(data):
    constraints, absolutes, props, crit = data
    risky = list(props[0].risks)
    risky[0] = replace(risky[0], guardrail="  ")
    broken = [replace(props[0], risks=tuple(risky))] + list(props[1:])
    findings = validate(constraints, absolutes, broken, crit)
    assert [f for f in findings if f.rule == "risk_field_empty"]


def test_absolute_language_in_headline_is_rejected(data):
    constraints, absolutes, props, crit = data
    assert "保证" in absolutes
    broken = [replace(props[1], headline="保证帮你找到客户")] + [props[0], props[2]]
    findings = validate(constraints, absolutes, broken, crit)
    assert [f for f in findings if f.rule == "absolutes_in_headline"]


def test_placeholder_words_are_rejected(data):
    constraints, absolutes, props, crit = data
    broken = [replace(props[0], audience_note="待" + "补充")] + list(props[1:])
    findings = validate(constraints, absolutes, broken, crit)
    assert [f for f in findings if f.rule == "placeholder"]


def test_clean_data_has_zero_findings(data):
    constraints, absolutes, props, crit = data
    assert validate(constraints, absolutes, props, crit) == []
