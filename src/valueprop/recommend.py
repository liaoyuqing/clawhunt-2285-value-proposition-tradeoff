"""Derive the recommendation narrative from the numbers, so text cannot drift from the matrix."""
from __future__ import annotations

from dataclasses import dataclass

from .loader import Criteria, Proposition
from .scoring import Row, Scenario, Sensitivity


@dataclass(frozen=True)
class Recommendation:
    winner: str
    winner_name: str
    runner_up: str
    headline: str
    why_short: str
    usage_note: str
    flip_sentence: str
    verdict_sentence: str
    actions: tuple[str, ...]
    roadmap: str
    when_to_revisit: str


def _gaps(win: Row, other: Row, crit: Criteria) -> list[tuple[str, float]]:
    rows = [(d.label, round(win.dims[d.key] - other.dims[d.key], 4)) for d in crit.dimensions]
    return sorted(rows, key=lambda kv: -kv[1])


def recommend(
    propositions: list[Proposition],
    crit: Criteria,
    rows: list[Row],
    scenarios: list[Scenario],
    sens: Sensitivity,
) -> Recommendation:
    by_id = {p.id: p for p in propositions}
    win = next(r for r in rows if r.prop_id == sens.base_winner)
    run = next(r for r in rows if r.prop_id == sens.nearest_rival)
    winner = by_id[win.prop_id]
    runner = by_id[run.prop_id]

    gaps = _gaps(win, run, crit)
    biggest = gaps[0]
    thinnest = gaps[-1]

    headline = f"用 {winner.id}「{winner.name}」作为对外主主张：{winner.headline}"

    def _gap_phrase(label: str, delta: float) -> str:
        if delta >= 0:
            return f"{label}上领先 {delta:.2f} 分"
        return f"{label}上落后 {abs(delta):.2f} 分"

    why = (
        f"在主口径下 {winner.id} 得 {win.total:.2f} 分，领先次选 {runner.id} {sens.margin:.2f} 分；"
        f"拉得最开的是{_gap_phrase(biggest[0], biggest[1])}，"
        f"最接近的是{_gap_phrase(thinnest[0], thinnest[1])}。"
    )

    usage = (
        f"对外一句话只用 {winner.id} 的主张句；对内把三条支撑点当成三项运营指标挂在驾驶舱，"
        "每季度按观察窗复盘一次，指标不达标就按风险表的止损线收紧话术。"
    )

    gap_lines = tuple(f"{winner.id} 在 {label} 上领先 {delta:.2f} 分" for label, delta in gaps)

    label_of = {d.key: d.label for d in crit.dimensions}

    if sens.flip_delta is None:
        flip = f"任何单轴权重调整都无法让 {runner.id} 反超，翻转点落在权重下限之外。"
    else:
        src_key, dst_key = str(sens.flip_axis).split("->")
        src, dst = label_of[src_key], label_of[dst_key]
        flip = (
            f"把{src}的权重下调 {sens.flip_delta:.3f} 并等量转给{dst}时 {runner.id} 才反超；"
            f"这一步等于抽掉{src}权重的 {sens.flip_share * 100:.0f}%，在合理评审分歧内不会发生。"
        )

    threshold = crit.sensitivity.win_rate_threshold
    wr = sens.win_rate_weights_only[winner.id]
    flip_value = sens.flip_delta or 0.0
    if sens.verdict == "stable":
        verdict = (
            f"权重容差抽样里 {winner.id} 的第一占比 {wr * 100:.2f}%，高于 {threshold * 100:.0f}% 门槛，"
            f"且翻转幅度 {flip_value:.2f} 不低于 0.05，判定为稳健。"
        )
    elif sens.verdict == "leaning":
        dst_label = label_of[str(sens.flip_axis).split("->")[1]]
        verdict = (
            f"翻转幅度只有 {flip_value:.2f}，略偏；若评审更看重{dst_label}，排名会变，需要把敏感性表一并交付。"
        )
    else:
        verdict = (
            f"翻转幅度 {flip_value:.2f} 小于 0.05，判定为脆弱；"
            "权重稍改就换结论，此时不应只交一个首选，而应并列交付两套并说明适用边界。"
        )
    other = [s for s in scenarios if s.key != "base"]
    if other:
        s = other[0]
        verdict += f"在「{s.label}」情景下第一仍是 {s.winner}，领先 {s.margin:.2f} 分。"

    metrics = "、".join(m.name for m in [sup.metric for sup in winner.supports])
    actions = (
        f"把主张句「{winner.headline}」固定在官网首屏、小程序会员端首页与招商物料三处，其余文字只做解释。",
        f"三条支撑点分别对应 {metrics}，全部进驾驶舱，按各自观察窗验收。",
        f"把 {winner.id} 的承诺过度风险写成话术红线，销售与运营入职培训时逐条过一遍。",
        f"次选 {runner.id}「{runner.name}」保留为季度复盘时的对照主张，用于检验主主张是否被市场误读。",
    )

    roadmap = (
        "第 1 阶段先跑主张句与三条指标口径；第 3 阶段资源对接上线后按月出数；"
        "第 5 阶段用驾驶舱数据对外披露首批实测值；第 6 阶段按季度复盘决定是否升格为对外品牌主张。"
    )
    revisit = (
        "三种情况需要重跑本表：任一支撑点连续两个观察窗低于目标七成；"
        "评审把可兑现度权重抬到 0.60 以上；首期范围新增了签约或结算能力。"
    )

    return Recommendation(
        winner=winner.id,
        winner_name=winner.name,
        runner_up=runner.id,
        headline=headline,
        why_short=why,
        usage_note=usage,
        flip_sentence=flip,
        verdict_sentence=verdict,
        actions=actions,
        roadmap=roadmap,
        when_to_revisit=revisit,
    )
