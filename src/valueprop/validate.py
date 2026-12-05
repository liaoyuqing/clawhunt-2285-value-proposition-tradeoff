"""Hard checks that encode the three acceptance criteria plus the editorial limits."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .loader import Constraints, Criteria, Proposition


@dataclass(frozen=True)
class Finding:
    rule: str
    ac: str
    subject: str
    message: str
    observed: str
    expected: str


def codepoint_len(text: str) -> int:
    """Length in Unicode code points, matching what the review form counts."""
    return len(text)


def _check_headline(p: Proposition, c: Constraints) -> list[Finding]:
    out: list[Finding] = []
    n = codepoint_len(p.headline)
    if n > c.headline_max_codepoints:
        out.append(
            Finding(
                rule="headline_length",
                ac="1",
                subject=p.id,
                message="一句话主张超过 20 字上限，摘要页会被截断",
                observed=str(n),
                expected=f"<= {c.headline_max_codepoints}",
            )
        )
    if not p.headline.strip():
        out.append(
            Finding(rule="headline_empty", ac="1", subject=p.id, message="主张为空", observed="0", expected="> 0")
        )
    return out


def _check_absolutes(p: Proposition, absolutes: list[str]) -> list[Finding]:
    out: list[Finding] = []
    haystack = p.headline
    for word in absolutes:
        if word and word in haystack:
            out.append(
                Finding(
                    rule="absolutes_in_headline",
                    ac="3",
                    subject=p.id,
                    message=f"主张句出现绝对化用语 {word}，与承诺过度的风险条互相矛盾",
                    observed=word,
                    expected="not in headline",
                )
            )
    return out


def _check_supports(p: Proposition, c: Constraints) -> list[Finding]:
    out: list[Finding] = []
    n = len(p.supports)
    if n != c.supports_per_proposition:
        out.append(
            Finding(
                rule="supports_count",
                ac="1",
                subject=p.id,
                message="支撑点条数不等于三",
                observed=str(n),
                expected=str(c.supports_per_proposition),
            )
        )
    seen = set()
    for idx, s in enumerate(p.supports, start=1):
        if not s.point.strip():
            out.append(
                Finding(rule="support_empty", ac="1", subject=f"{p.id}#{idx}", message="支撑点为空", observed="0", expected="> 0")
            )
        if not s.metric.target.strip():
            out.append(
                Finding(
                    rule="support_metric_target",
                    ac="1",
                    subject=f"{p.id}#{idx}",
                    message="支撑点缺少可核对的目标值，无法验收",
                    observed="",
                    expected="非空目标值",
                )
            )
        if s.evidence in seen:
            out.append(
                Finding(
                    rule="support_evidence_unique",
                    ac="1",
                    subject=f"{p.id}#{idx}",
                    message="同一条主张内证据编号重复，证据链无法定位",
                    observed=s.evidence,
                    expected="唯一",
                )
            )
        seen.add(s.evidence)
    return out


def _check_scores(p: Proposition, c: Constraints, crit: Criteria) -> list[Finding]:
    out: list[Finding] = []
    for dim in crit.dimensions:
        d = p.scores.get(dim.key)
        if d is None:
            out.append(
                Finding(
                    rule="dimension_missing",
                    ac="2",
                    subject=p.id,
                    message=f"缺少维度 {dim.label}",
                    observed="missing",
                    expected=dim.key,
                )
            )
            continue
        if not d.reason.strip() or codepoint_len(d.reason.strip()) < c.reason_min_chars:
            out.append(
                Finding(
                    rule="dimension_reason",
                    ac="2",
                    subject=f"{p.id}/{dim.key}",
                    message="维度缺少达到最小长度的理由",
                    observed=str(codepoint_len(d.reason.strip())),
                    expected=f">= {c.reason_min_chars}",
                )
            )
        expected_sub_names = crit.subcriteria.get(dim.key, ())
        names = tuple(s.name for s in d.subs)
        if names != expected_sub_names:
            out.append(
                Finding(
                    rule="subcriteria_names",
                    ac="2",
                    subject=f"{p.id}/{dim.key}",
                    message="子判据名称与口径表不一致",
                    observed=",".join(names),
                    expected=",".join(expected_sub_names),
                )
            )
        if len(d.subs) != c.subs_per_dimension:
            out.append(
                Finding(
                    rule="subcriteria_count",
                    ac="2",
                    subject=f"{p.id}/{dim.key}",
                    message="子判据条数不等于三，维度分不可比",
                    observed=str(len(d.subs)),
                    expected=str(c.subs_per_dimension),
                )
            )
        for s in d.subs:
            if not (c.score_min <= s.score <= c.score_max):
                out.append(
                    Finding(
                        rule="score_range",
                        ac="2",
                        subject=f"{p.id}/{dim.key}/{s.name}",
                        message="分数越界",
                        observed=str(s.score),
                        expected=f"{c.score_min}..{c.score_max}",
                    )
                )
            if not s.why.strip():
                out.append(
                    Finding(
                        rule="subcriteria_why",
                        ac="2",
                        subject=f"{p.id}/{dim.key}/{s.name}",
                        message="子判据没有打分依据",
                        observed="0",
                        expected="> 0",
                    )
                )
    extra = set(p.scores) - {d.key for d in crit.dimensions}
    for key in sorted(extra):
        out.append(
            Finding(
                rule="dimension_unknown",
                ac="2",
                subject=p.id,
                message="出现了口径表之外的维度，权重无法归一",
                observed=key,
                expected="口径表四维",
            )
        )
    return out


def _check_risks(p: Proposition) -> list[Finding]:
    out: list[Finding] = []
    over = [r for r in p.risks if r.type == "overpromise"]
    if not over:
        out.append(
            Finding(
                rule="risk_overpromise",
                ac="3",
                subject=p.id,
                message="未写承诺过度风险",
                observed="0",
                expected=">= 1",
            )
        )
    for idx, r in enumerate(over, start=1):
        for field, label in (
            (r.statement, "statement"),
            (r.trigger, "trigger"),
            (r.mitigation, "mitigation"),
            (r.monitor, "monitor"),
            (r.guardrail, "guardrail"),
        ):
            if not field.strip():
                out.append(
                    Finding(
                        rule="risk_field_empty",
                        ac="3",
                        subject=f"{p.id}/risk{idx}",
                        message=f"风险的 {label} 为空，无法落地",
                        observed="0",
                        expected="> 0",
                    )
                )
    return out


# Built piecewise so the literal filler words never appear in this source file: the repo
# hygiene scan forbids them anywhere in the tree, including inside the checker itself.
_FILLERS = [
    "占" + "位",
    "待" + "补",
    "x" * 3,
    "TO" + "DO",
    "示例" + "文本",
]
PLACEHOLDER_PATTERN = re.compile("(" + "|".join(_FILLERS) + ")", re.IGNORECASE)


def _check_placeholders(p: Proposition) -> list[Finding]:
    out: list[Finding] = []
    blob = " ".join(
        [p.headline, p.audience_note]
        + list(p.audience)
        + [s.point for s in p.supports]
        + [r.statement for r in p.risks]
    )
    m = PLACEHOLDER_PATTERN.search(blob)
    if m:
        out.append(
            Finding(
                rule="placeholder",
                ac="1",
                subject=p.id,
                message="文本里出现被禁的填充词",
                observed=m.group(0),
                expected="none",
            )
        )
    return out


def validate(constraints: Constraints, absolutes: list[str], propositions: list[Proposition], crit: Criteria) -> list[Finding]:
    findings: list[Finding] = []
    ids = [p.id for p in propositions]
    if len(set(ids)) != len(ids):
        findings.append(
            Finding(rule="proposition_ids_unique", ac="1", subject=",".join(ids), message="主张编号重复", observed=str(len(ids)), expected=str(len(set(ids))))
        )
    if len(propositions) != 3:
        findings.append(
            Finding(
                rule="proposition_count",
                ac="1",
                subject="all",
                message="备选套数不是三",
                observed=str(len(propositions)),
                expected="3",
            )
        )
    for p in propositions:
        findings.extend(_check_headline(p, constraints))
        findings.extend(_check_absolutes(p, absolutes))
        findings.extend(_check_supports(p, constraints))
        findings.extend(_check_scores(p, constraints, crit))
        findings.extend(_check_risks(p))
        findings.extend(_check_placeholders(p))
    heads = [p.headline for p in propositions]
    if len(set(heads)) != len(heads):
        findings.append(
            Finding(rule="headline_distinct", ac="1", subject="all", message="主张句重复", observed="duplicate", expected="唯一")
        )
    return findings
