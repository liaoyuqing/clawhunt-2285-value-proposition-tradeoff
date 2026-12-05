"""Weighted scoring matrix, named scenarios and a reproducible sensitivity analysis."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .loader import Criteria, Proposition


@dataclass(frozen=True)
class Row:
    prop_id: str
    name: str
    dims: dict[str, float]
    total: float
    rank: int


@dataclass(frozen=True)
class Scenario:
    key: str
    label: str
    weights: dict[str, float]
    totals: dict[str, float]
    winner: str
    runner_up: str
    margin: float


def normalize_weights(weights: dict[str, float]) -> dict[str, float]:
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("weights must sum to a positive number")
    return {k: v / total for k, v in weights.items()}


def dimension_scores(p: Proposition, crit: Criteria) -> dict[str, float]:
    """A dimension score is the unweighted mean of its three sub-criteria (1..5)."""
    out: dict[str, float] = {}
    for dim in crit.dimensions:
        subs = p.scores[dim.key].subs
        out[dim.key] = round(sum(s.score for s in subs) / len(subs), 4)
    return out


def build_matrix(propositions: list[Proposition], crit: Criteria) -> list[Row]:
    weights = normalize_weights({d.key: d.weight for d in crit.dimensions})
    rows: list[Row] = []
    for p in propositions:
        dims = dimension_scores(p, crit)
        total = round(sum(dims[d.key] * weights[d.key] for d in crit.dimensions), 4)
        rows.append(Row(prop_id=p.id, name=p.name, dims=dims, total=total, rank=0))
    ordered = sorted(rows, key=lambda r: (-r.total, r.prop_id))
    ranked = [
        Row(prop_id=r.prop_id, name=r.name, dims=r.dims, total=r.total, rank=i)
        for i, r in enumerate(ordered, start=1)
    ]
    return sorted(ranked, key=lambda r: r.prop_id)


def named_scenarios(
    propositions: list[Proposition],
    crit: Criteria,
    rows: list[Row],
) -> list[Scenario]:
    """Deterministic what-if variants; every variant is a plain weight override."""
    labels = [d.key for d in crit.dimensions]
    base = {d.key: d.weight for d in crit.dimensions}
    doubled = dict(base)
    double_deliv = dict(base)
    double_deliv["deliverability"] = 0.60
    double_impact = dict(base)
    double_impact["impact"] = 0.70
    double_prov = dict(base)
    double_prov["provability"] = 0.30
    variants: list[tuple[str, str, dict[str, float]]] = [
        ("base", "主口径 0.35/0.30/0.20/0.15", dict(base)),
        ("equal", "四维等权 各 0.25", {k: 1.0 for k in labels}),
        ("deliverability_heavy", "可兑现度加倍到 0.60", double_deliv),
        ("impact_heavy", "打动力加倍到 0.70", double_impact),
        ("provability_heavy", "可证明性加倍到 0.30", double_prov),
    ]
    out: list[Scenario] = []
    for key, label, raw_w in variants:
        w = normalize_weights(raw_w)
        totals = {r.prop_id: round(sum(r.dims[k] * w[k] for k in labels), 4) for r in rows}
        order = sorted(totals, key=lambda pid: (-totals[pid], pid))
        out.append(
            Scenario(
                key=key,
                label=label,
                weights={k: round(w[k], 4) for k in labels},
                totals=totals,
                winner=order[0],
                runner_up=order[1],
                margin=round(totals[order[0]] - totals[order[1]], 4),
            )
        )
    return out


@dataclass(frozen=True)
class Sensitivity:
    seed: int
    draws: int
    weight_jitter: float
    score_jitter: int
    win_rate_weights_only: dict[str, float]
    win_rate_scores_only: dict[str, float]
    win_rate_combined: dict[str, float]
    total_min: dict[str, float]
    total_max: dict[str, float]
    rank_mode: dict[str, int]
    rank_p1_share: dict[str, float]
    base_winner: str
    margin: float
    nearest_rival: str
    flip_delta: float | None
    flip_axis: str | None
    flip_share: float | None
    weight_floor: float
    verdict: str
    notes: tuple[str, ...] = field(default=())


def _subcube(propositions: list[Proposition], crit: Criteria) -> np.ndarray:
    """(P, D, S) array of raw sub-criteria scores."""
    return np.array(
        [[[s.score for s in p.scores[d.key].subs] for d in crit.dimensions] for p in propositions],
        dtype=float,
    )


def _totals(subs: np.ndarray, weights: np.ndarray) -> np.ndarray:
    return subs.mean(axis=2) @ weights


def _rank_column(totals: np.ndarray, index: int) -> np.ndarray:
    order = np.argsort(-totals, axis=1)
    ranks = np.empty_like(order)
    np.put_along_axis(ranks, order, np.arange(totals.shape[1])[None, :], axis=1)
    return ranks[:, index] + 1


def flip_analysis(
    rows: list[Row],
    labels: list[str],
    weights: dict[str, float],
    winner: str,
    rival: str,
    floor: float,
) -> tuple[float | None, str | None, float | None]:
    """Exact break-even for a single-axis weight transfer.

    Moving d points of weight from dimension src to dimension dst changes the lead of the
    winner over the rival by d * (gap[dst] - gap[src]), where gap is the winner-minus-rival
    dimension score. The smallest d that erases the margin is margin / (gap[src] - gap[dst]);
    it is reachable only while the source weight stays above the floor.
    """
    win = next(r for r in rows if r.prop_id == winner)
    run = next(r for r in rows if r.prop_id == rival)
    margin = win.total - run.total
    gaps = {k: win.dims[k] - run.dims[k] for k in labels}
    best: tuple[float, str, float] | None = None
    for src in labels:
        for dst in labels:
            if src == dst or gaps[src] <= gaps[dst]:
                continue
            delta = margin / (gaps[src] - gaps[dst])
            if delta <= 0 or weights[src] - delta < floor:
                continue
            share = delta / weights[src]
            if best is None or delta < best[0]:
                best = (delta, src + "->" + dst, share)
    if best is None:
        return (None, None, None)
    return (round(best[0], 4), best[1], round(best[2], 3))


def analyze(propositions: list[Proposition], crit: Criteria, base_rows: list[Row]) -> Sensitivity:
    sens = crit.sensitivity
    rng = np.random.default_rng(sens.seed)
    labels = [d.key for d in crit.dimensions]
    norm = normalize_weights({d.key: d.weight for d in crit.dimensions})
    base_weights = np.array([norm[k] for k in labels], dtype=float)
    subs = _subcube(propositions, crit)
    n_props = subs.shape[0]
    lo, hi = crit.constraints_score_range

    t_w = np.empty((sens.draws, n_props))
    t_s = np.empty((sens.draws, n_props))
    t_c = np.empty((sens.draws, n_props))
    for i in range(sens.draws):
        w = base_weights + rng.uniform(-sens.weight_jitter, sens.weight_jitter, size=len(labels))
        w = np.clip(w, 0.01, None)
        w = w / w.sum()
        jitter = rng.integers(-sens.score_jitter, sens.score_jitter + 1, size=subs.shape)
        s = np.clip(subs + jitter, lo, hi)
        t_w[i] = _totals(subs, w)
        t_s[i] = _totals(s, base_weights)
        t_c[i] = _totals(s, w)

    def win_rate(totals: np.ndarray) -> dict[str, float]:
        winners = totals.argmax(axis=1)
        return {propositions[k].id: round(float((winners == k).mean()), 4) for k in range(n_props)}

    total_min = {propositions[k].id: round(float(t_c[:, k].min()), 4) for k in range(n_props)}
    total_max = {propositions[k].id: round(float(t_c[:, k].max()), 4) for k in range(n_props)}
    rank_mode: dict[str, int] = {}
    rank_p1_share: dict[str, float] = {}
    for k in range(n_props):
        r = _rank_column(t_c, k)
        rank_mode[propositions[k].id] = int(np.bincount(r).argmax())
        rank_p1_share[propositions[k].id] = round(float((r == 1).mean()), 4)

    ordered = sorted(base_rows, key=lambda r: r.rank)
    base_winner = ordered[0].prop_id
    margin = round(ordered[0].total - ordered[1].total, 4)
    rival = ordered[1].prop_id

    weight_floor = 0.01
    base_w = {k: float(v) for k, v in zip(labels, base_weights)}
    flip_delta, flip_axis, flip_share = flip_analysis(base_rows, labels, base_w, base_winner, rival, weight_floor)

    wr_w = win_rate(t_w)[base_winner]
    notes: list[str] = []
    verdict = "stable"
    if flip_delta is None:
        notes.append("任何单轴权重调整都无法让次选反超：翻转点落在权重下限之外。")
    else:
        src, dst = str(flip_axis).split("->")
        if flip_delta < 0.05:
            verdict = "fragile"
        elif flip_delta < 0.10:
            verdict = "leaning"
        notes.append(
            "最薄的一轴：把 " + src + " 的权重下调 " + f"{flip_delta:.3f}"
            + "（相当于该维权重的 " + f"{flip_share * 100:.0f}%" + "）并等量转给 " + dst + "，次选即反超。"
        )
    if wr_w < sens.win_rate_threshold:
        notes.append(
            "权重容差抽样里首选胜率 " + f"{wr_w:.2%}" + "，低于 " + f"{sens.win_rate_threshold:.0%}"
            + " 的门槛：结论对权重设定敏感，需要靠敏感性表对外说明。"
        )

    return Sensitivity(
        seed=sens.seed,
        draws=sens.draws,
        weight_jitter=sens.weight_jitter,
        score_jitter=sens.score_jitter,
        win_rate_weights_only=win_rate(t_w),
        win_rate_scores_only=win_rate(t_s),
        win_rate_combined=win_rate(t_c),
        total_min=total_min,
        total_max=total_max,
        rank_mode=rank_mode,
        rank_p1_share=rank_p1_share,
        base_winner=base_winner,
        margin=margin,
        nearest_rival=rival,
        flip_delta=flip_delta,
        flip_axis=flip_axis,
        flip_share=flip_share,
        weight_floor=weight_floor,
        verdict=verdict,
        notes=tuple(notes),
    )
