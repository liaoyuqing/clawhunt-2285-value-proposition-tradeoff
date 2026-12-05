"""Load and type the proposition / criteria data files."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import yaml


@dataclass(frozen=True)
class Metric:
    name: str
    unit: str
    target: str
    window: str


@dataclass(frozen=True)
class Support:
    point: str
    evidence: str
    metric: Metric


@dataclass(frozen=True)
class Risk:
    type: str
    statement: str
    trigger: str
    mitigation: str
    monitor: str
    guardrail: str


@dataclass(frozen=True)
class SubScore:
    name: str
    score: int
    why: str


@dataclass(frozen=True)
class DimensionScore:
    key: str
    reason: str
    subs: tuple[SubScore, ...]


@dataclass(frozen=True)
class Proposition:
    id: str
    name: str
    emphasis: str
    headline: str
    audience: tuple[str, ...]
    audience_note: str
    supports: tuple[Support, ...]
    risks: tuple[Risk, ...]
    scores: Mapping[str, DimensionScore]


@dataclass(frozen=True)
class Constraints:
    headline_max_codepoints: int
    supports_per_proposition: int
    subs_per_dimension: int
    score_min: int
    score_max: int
    reason_min_chars: int


@dataclass(frozen=True)
class Dimension:
    key: str
    label: str
    weight: float
    question: str


@dataclass(frozen=True)
class Sensitivity:
    seed: int
    weight_jitter: float
    score_jitter: int
    draws: int
    equal_weight_scenario: bool
    win_rate_threshold: float


@dataclass(frozen=True)
class Criteria:
    dimensions: tuple[Dimension, ...]
    subcriteria: Mapping[str, tuple[str, ...]]
    sensitivity: Sensitivity

    @property
    def constraints_score_range(self) -> tuple[int, int]:
        """Valid sub-criteria score range, 1..5."""
        return (1, 5)


def _read_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_propositions(path: Path) -> tuple[Constraints, list[str], list[Proposition]]:
    raw = _read_yaml(path)
    if not isinstance(raw, dict):
        raise ValueError("propositions file must be a mapping")
    c = raw["constraints"]
    constraints = Constraints(
        headline_max_codepoints=int(c["headline_max_codepoints"]),
        supports_per_proposition=int(c["supports_per_proposition"]),
        subs_per_dimension=int(c["subs_per_dimension"]),
        score_min=int(c["score_min"]),
        score_max=int(c["score_max"]),
        reason_min_chars=int(c["reason_min_chars"]),
    )
    absolutes = [str(x) for x in raw.get("absolutes", [])]
    props: list[Proposition] = []
    for item in raw["propositions"]:
        supports = tuple(
            Support(
                point=str(s["point"]),
                evidence=str(s["evidence"]),
                metric=Metric(
                    name=str(s["metric"]["name"]),
                    unit=str(s["metric"]["unit"]),
                    target=str(s["metric"]["target"]),
                    window=str(s["metric"]["window"]),
                ),
            )
            for s in item["supports"]
        )
        risks = tuple(
            Risk(
                type=str(r["type"]),
                statement=str(r["statement"]),
                trigger=str(r["trigger"]),
                mitigation=str(r["mitigation"]),
                monitor=str(r["monitor"]),
                guardrail=str(r["guardrail"]),
            )
            for r in item["risks"]
        )
        scores: dict[str, DimensionScore] = {}
        for key, dim in item["scores"].items():
            subs = tuple(
                SubScore(name=str(s["name"]), score=int(s["score"]), why=str(s["why"]))
                for s in dim["subs"]
            )
            scores[str(key)] = DimensionScore(key=str(key), reason=str(dim["reason"]), subs=subs)
        props.append(
            Proposition(
                id=str(item["id"]),
                name=str(item["name"]),
                emphasis=str(item["emphasis"]),
                headline=str(item["headline"]),
                audience=tuple(str(a) for a in item["audience"]),
                audience_note=str(item["audience_note"]),
                supports=supports,
                risks=risks,
                scores=scores,
            )
        )
    return constraints, absolutes, props


def load_criteria(path: Path) -> Criteria:
    raw = _read_yaml(path)
    dims = tuple(
        Dimension(
            key=str(d["key"]),
            label=str(d["label"]),
            weight=float(d["weight"]),
            question=str(d["question"]),
        )
        for d in raw["dimensions"]
    )
    sub = {str(k): tuple(str(x) for x in v) for k, v in raw["subcriteria"].items()}
    s = raw["sensitivity"]
    sens = Sensitivity(
        seed=int(s["seed"]),
        weight_jitter=float(s["weight_jitter"]),
        score_jitter=int(s["score_jitter"]),
        draws=int(s["draws"]),
        equal_weight_scenario=bool(s["equal_weight_scenario"]),
        win_rate_threshold=float(s.get("win_rate_threshold", 0.95)),
    )
    return Criteria(dimensions=dims, subcriteria=sub, sensitivity=sens)
