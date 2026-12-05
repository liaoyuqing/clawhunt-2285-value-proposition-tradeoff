"""Build the Word deliverable from the same data the Markdown is built from."""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from .loader import Criteria, Constraints, Proposition
from .recommend import Recommendation
from .scoring import Row, Scenario, Sensitivity

CJK_FONT = "微软雅黑"
ACCENT = RGBColor(0x1F, 0x4E, 0x79)


def _set_base_font(doc: Document) -> None:
    style = doc.styles["Normal"]
    style.font.name = CJK_FONT
    style.font.size = Pt(10.5)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    for section in doc.sections:
        section.top_margin = Pt(56)
        section.bottom_margin = Pt(56)


def _heading(doc: Document, text: str, level: int) -> None:
    p = doc.add_heading(level=level)
    run = p.add_run(text)
    run.font.name = CJK_FONT
    run.element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    run.font.color.rgb = ACCENT


def _para(doc: Document, text: str, bold_prefix: str | None = None) -> None:
    p = doc.add_paragraph()
    if bold_prefix:
        r = p.add_run(bold_prefix)
        r.bold = True
        r.font.name = CJK_FONT
        r.element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    run = p.add_run(text)
    run.font.name = CJK_FONT
    run.element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)


def _table(doc: Document, header: list[str], body: list[list[str]]) -> None:
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        cell = table.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(h)
        run.bold = True
        run.font.name = CJK_FONT
        run.element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    for row in body:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(value)
            run.font.name = CJK_FONT
            run.element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)


def build_docx(
    path: Path,
    constraints: Constraints,
    propositions: list[Proposition],
    crit: Criteria,
    rows: list[Row],
    scenarios: list[Scenario],
    sens: Sensitivity,
    rec: Recommendation,
) -> Path:
    doc = Document()
    _set_base_font(doc)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tr = title.add_run("会员空间平台 · 价值主张备选三套与取舍分析")
    tr.bold = True
    tr.font.size = Pt(20)
    tr.font.name = CJK_FONT
    tr.element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)
    tr.font.color.rgb = ACCENT

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sr = sub.add_run("版本 1.0　｜　三套备选、四维加权矩阵、敏感性分析与推荐结论")
    sr.font.size = Pt(9)
    sr.font.name = CJK_FONT
    sr.element.rPr.rFonts.set(qn("w:eastAsia"), CJK_FONT)

    _heading(doc, "一、结论先行", 1)
    _para(doc, rec.headline, "推荐：" )
    _para(doc, rec.why_short, "为什么：")
    _para(doc, rec.usage_note, "怎么用：")

    _heading(doc, "二、三套价值主张", 1)
    _para(
        doc,
        "每套主张给出主张句、三条支撑点、目标人群与一项承诺过度风险。"
        "主张句按码点计数，上限 " + str(constraints.headline_max_codepoints) + " 字；"
        "每条支撑点都挂一个可核对指标，便于上线后按观察窗验收。",
    )
    for p in propositions:
        _heading(doc, p.id + " · " + p.name + "（侧重：" + p.emphasis + "）", 2)
        _para(doc, p.headline + "（" + str(len(p.headline)) + " 字）", "一句话主张：")
        _para(doc, "", "三条支撑点")
        _table(
            doc,
            ["#", "支撑点", "可核对指标", "目标值", "观察窗"],
            [
                [
                    str(i),
                    s.point,
                    s.metric.name + "（" + s.metric.unit + "，证据 " + s.evidence + "）",
                    s.metric.target,
                    s.metric.window,
                ]
                for i, s in enumerate(p.supports, start=1)
            ],
        )
        _para(doc, "；".join(p.audience) + "。" + p.audience_note, "适合的目标人群：")
        _para(doc, "", "承诺过度的风险")
        for r in p.risks:
            _table(
                doc,
                ["项目", "内容"],
                [
                    ["风险描述", r.statement],
                    ["触发条件", r.trigger],
                    ["收敛做法", r.mitigation],
                    ["观测指标", r.monitor],
                    ["止损线", r.guardrail],
                ],
            )
        doc.add_paragraph("")

    _heading(doc, "三、取舍分析表", 1)
    _para(
        doc,
        "四个维度按主口径加权：打动力 0.35、可兑现度 0.30、差异化 0.20、可证明性 0.15。"
        "每个维度下有三个子判据，各自 1 到 5 分，维度分取三项算术平均，总分取维度分的加权和。",
    )
    header = ["备选"] + [d.label + " " + format(d.weight, ".2f") for d in crit.dimensions] + ["加权总分", "排名"]
    body = []
    for r in rows:
        body.append(
            [r.prop_id + " " + r.name]
            + [format(r.dims[d.key], ".2f") for d in crit.dimensions]
            + [format(r.total, ".2f"), str(r.rank)]
        )
    _table(doc, header, body)

    _heading(doc, "四、逐维打分与理由", 1)
    for d in crit.dimensions:
        _heading(doc, d.label + "（权重 " + format(d.weight, ".2f") + "）", 2)
        _para(doc, d.question, "这一维回答什么问题：")
        sub_header = ["备选"] + list(crit.subcriteria[d.key]) + ["维度分", "理由"]
        sub_body = []
        for p in propositions:
            sc = p.scores[d.key]
            dim_value = next(r.dims[d.key] for r in rows if r.prop_id == p.id)
            sub_body.append(
                [p.id]
                + [str(s.score) for s in sc.subs]
                + [format(dim_value, ".2f"), sc.reason]
            )
        _table(doc, sub_header, sub_body)
        for p in propositions:
            sc = p.scores[d.key]
            detail = "；".join(s.name + " " + str(s.score) + " 分：" + s.why for s in sc.subs)
            _para(doc, detail, p.id + " 打分依据：")
        doc.add_paragraph("")

    _heading(doc, "五、敏感性分析", 1)
    _para(
        doc,
        "结论不是只看一个权重设定。下面同时给出五个命名情景、两组随机扰动和一条精确翻转点，"
        "用来回答一个问题：如果评审对权重的看法与本文不同，结论会不会改。",
    )
    scen_header = ["情景"] + [d.label for d in crit.dimensions] + ["A", "B", "C", "第一", "领先幅度"]
    scen_body = []
    for s in scenarios:
        scen_body.append(
            [s.label]
            + [format(s.weights[d.key], ".2f") for d in crit.dimensions]
            + [format(s.totals[k], ".2f") for k in ["A", "B", "C"]]
            + [s.winner, format(s.margin, ".2f")]
        )
    _table(doc, scen_header, scen_body)

    _para(
        doc,
        "权重在每维上按正负 " + format(sens.weight_jitter, ".2f") + " 均匀扰动后重新归一，"
        "子判据按正负 " + str(sens.score_jitter) + " 的整数扰动并夹在 1 到 5 之间，种子 "
        + str(sens.seed) + "，抽样 " + str(sens.draws) + " 次。",
        "随机扰动：",
    )
    _table(
        doc,
        ["备选", "仅扰权重时第一占比", "仅扰分数时第一占比", "同时扰动第一占比", "总分区间"],
        [
            [
                pid,
                format(sens.win_rate_weights_only[pid] * 100, ".2f") + "%",
                format(sens.win_rate_scores_only[pid] * 100, ".2f") + "%",
                format(sens.win_rate_combined[pid] * 100, ".2f") + "%",
                format(sens.total_min[pid], ".2f") + " 到 " + format(sens.total_max[pid], ".2f"),
            ]
            for pid in ["A", "B", "C"]
        ],
    )
    _para(doc, rec.flip_sentence, "翻转点：")
    _para(doc, rec.verdict_sentence, "稳健性：")

    _heading(doc, "六、推荐与执行要点", 1)
    _para(doc, rec.headline, "推荐结论：")
    _para(doc, rec.why_short, "依据：")
    _para(doc, "", "执行要点：")
    for i, line in enumerate(rec.actions, start=1):
        _para(doc, line, str(i) + ". ")
    _para(doc, rec.roadmap, "落地顺序：")
    _para(doc, rec.when_to_revisit, "复评条件：")

    _heading(doc, "七、附录：口径来源与复算方式", 1)
    _para(
        doc,
        "权重不是拍脑袋定的：可兑现度给到 0.30 是因为这一版主张要伴随首期上线对外讲，讲完做不到比讲得平淡更伤；"
        "打动力 0.35 略高，是因为主张的首要任务是让会员企业主愿意读下去；"
        "差异化 0.20 与可证明性 0.15 权重较低，但它们决定主张在同类空间里站不站得住，所以仍保留为独立维度。",
        "权重来由：",
    )
    appendix_body = []
    for d in crit.dimensions:
        subs = "、".join(crit.subcriteria[d.key])
        appendix_body.append([d.label, format(d.weight, ".2f"), d.question, subs])
    _table(doc, ["维度", "权重", "这一维回答的问题", "三个子判据"], appendix_body)
    _para(
        doc,
        "维度分取三个子判据的算术平均，总分取维度分与权重的加权和；随机扰动用固定种子，同一份数据重跑得到同一组数字。"
        "矩阵、情景表与敏感性数字都由脚本从数据文件算出，改分数后重跑即可得到新表，不需要手工改文档。",
        "复算方式：",
    )
    _para(
        doc,
        "仓库内 data 目录存放三套主张与评分口径，src 目录存放校验、加权、扰动与文档生成代码，out 目录存放机器可读的矩阵与日志。",
        "文件分工：",
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(path))
    return path
