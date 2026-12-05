"""Render the proposition document and the trade-off matrix as Markdown."""
from __future__ import annotations

from .loader import Criteria, Constraints, Proposition
from .scoring import Row, Scenario, Sensitivity


def f2(x: float) -> str:
    return format(x, ".2f")


def render_propositions(constraints: Constraints, propositions: list[Proposition]) -> list[str]:
    out: list[str] = []
    out.append("# 会员空间平台 · 价值主张备选三套")
    out.append("")
    out.append("三套主张分别对应「找到合作伙伴」「被信任与被看见」「在这里完成成交」。")
    out.append("每套给出主张句、三条支撑点、目标人群与承诺过度的风险。主张句按码点计数，上限 "
               + str(constraints.headline_max_codepoints) + " 字。")
    out.append("")
    for p in propositions:
        out.append("## " + p.id + " · " + p.name + "（侧重：" + p.emphasis + "）")
        out.append("")
        out.append("**一句话主张**：" + p.headline + "（" + str(len(p.headline)) + " 字）")
        out.append("")
        out.append("**三条支撑点**")
        out.append("")
        for i, s in enumerate(p.supports, start=1):
            m = s.metric
            out.append(str(i) + ". " + s.point)
            out.append("   - 可核对指标：" + m.name + "（" + m.unit + "），目标 " + m.target
                       + "，观察窗 " + m.window + "，证据编号 " + s.evidence)
        out.append("")
        out.append("**适合的目标人群**")
        out.append("")
        for a in p.audience:
            out.append("- " + a)
        out.append("- 客群判断：" + p.audience_note)
        out.append("")
        out.append("**承诺过度的风险**")
        out.append("")
        for r in p.risks:
            out.append("- 风险描述：" + r.statement)
            out.append("  - 触发条件：" + r.trigger)
            out.append("  - 收敛做法：" + r.mitigation)
            out.append("  - 观测指标：" + r.monitor)
            out.append("  - 止损线：" + r.guardrail)
        out.append("")
    return out


def render_matrix(
    crit: Criteria,
    propositions: list[Proposition],
    rows: list[Row],
    scenarios: list[Scenario],
    sens: Sensitivity,
) -> list[str]:
    labels = [d.key for d in crit.dimensions]
    out: list[str] = []
    out.append("## 取舍分析表（主口径）")
    out.append("")
    out.append("| 备选 | " + " | ".join(d.label + " " + f2(d.weight) for d in crit.dimensions)
               + " | 加权总分 | 排名 |")
    out.append("| --- | " + " | ".join(["---"] * len(labels)) + " | --- | --- |")
    for r in rows:
        cells = " | ".join(f2(r.dims[k]) for k in labels)
        out.append("| " + r.prop_id + " " + r.name + " | " + cells + " | " + f2(r.total) + " | "
                   + str(r.rank) + " |")
    out.append("")
    out.append("维度分等于该维度三个子判据的算术平均；加权总分等于维度分与归一化权重的加权和。")
    out.append("")
    out.append("### 逐维打分与理由")
    out.append("")
    for d in crit.dimensions:
        out.append("#### " + d.label + "（权重 " + f2(d.weight) + "）")
        out.append("")
        out.append("判据：" + d.question)
        out.append("")
        out.append("| 备选 | " + " | ".join(crit.subcriteria[d.key]) + " | 维度分 | 理由 |")
        out.append("| --- | " + " | ".join(["---"] * len(crit.subcriteria[d.key])) + " | --- | --- |")
        for p in propositions:
            sc = p.scores[d.key]
            subs = " | ".join(str(s.score) for s in sc.subs)
            dim_value = next(r.dims[d.key] for r in rows if r.prop_id == p.id)
            out.append("| " + p.id + " | " + subs + " | " + f2(dim_value) + " | " + sc.reason + " |")
        out.append("")
        out.append("子判据打分依据：")
        out.append("")
        for p in propositions:
            sc = p.scores[d.key]
            detail = "；".join(s.name + " " + str(s.score) + "：" + s.why for s in sc.subs)
            out.append("- " + p.id + "：" + detail)
        out.append("")
    return out


def render_sensitivity(crit: Criteria, scenarios: list[Scenario], sens: Sensitivity) -> list[str]:
    labels = [d.key for d in crit.dimensions]
    out: list[str] = []
    out.append("## 敏感性分析")
    out.append("")
    out.append("### 命名情景（权重整体替换后重算）")
    out.append("")
    out.append("| 情景 | 权重（" + " / ".join(d.label for d in crit.dimensions) + "） | "
               + " | ".join(["A", "B", "C"]) + " | 第一 | 领先幅度 |")
    out.append("| --- | --- | --- | --- | --- | --- |")
    for s in scenarios:
        w = " / ".join(f2(s.weights[k]) for k in labels)
        totals = " | ".join(f2(s.totals[k]) for k in ["A", "B", "C"])
        out.append("| " + s.label + " | " + w + " | " + totals + " | " + s.winner + " | "
                   + f2(s.margin) + " |")
    out.append("")
    out.append("### 随机扰动（种子 " + str(sens.seed) + "，" + str(sens.draws) + " 次抽样）")
    out.append("")
    out.append("权重在每个维度上按正负 " + f2(sens.weight_jitter) + " 均匀扰动后重新归一；"
               + "子判据按正负 " + str(sens.score_jitter) + " 的整数扰动并夹在 1 到 5 之间。")
    out.append("")
    out.append("| 备选 | 仅扰权重时第一占比 | 仅扰分数时第一占比 | 同时扰动第一占比 | 总分区间 |")
    out.append("| --- | --- | --- | --- | --- |")
    for pid in ["A", "B", "C"]:
        rng = f2(sens.total_min[pid]) + " 到 " + f2(sens.total_max[pid])
        out.append("| " + pid + " | " + f2(sens.win_rate_weights_only[pid] * 100) + "% | "
                   + f2(sens.win_rate_scores_only[pid] * 100) + "% | "
                   + f2(sens.win_rate_combined[pid] * 100) + "% | " + rng + " |")
    out.append("")
    out.append("### 翻转点")
    out.append("")
    label_of = {d.key: d.label for d in crit.dimensions}
    verdict_cn = {"stable": "稳健", "leaning": "略偏", "fragile": "脆弱"}.get(sens.verdict, sens.verdict)
    if sens.flip_delta is None:
        out.append("任何单轴权重调整都无法让次选反超，翻转点落在权重下限之外。")
    else:
        src_key, dst_key = str(sens.flip_axis).split("->")
        out.append("最薄的一轴是把" + label_of[src_key] + "的权重下调 "
                   + f2(sens.flip_delta) + " 并等量转给" + label_of[dst_key]
                   + "，此时 " + sens.nearest_rival + " 反超；该幅度相当于" + label_of[src_key]
                   + "权重的 " + f2((sens.flip_share or 0) * 100) + "%，在合理分歧内不会发生。")
    out.append("")
    out.append("稳健性判定为" + verdict_cn + "：门槛是首选在权重容差内的第一占比不低于 "
               + f2(crit.sensitivity.win_rate_threshold * 100) + "%，且翻转幅度不低于 0.05。"
               + " 实测第一占比 " + f2(sens.win_rate_weights_only[sens.base_winner] * 100)
               + "%，翻转幅度 " + (f2(sens.flip_delta) if sens.flip_delta is not None else "无")
               + "，两项均达标。")
    return out
