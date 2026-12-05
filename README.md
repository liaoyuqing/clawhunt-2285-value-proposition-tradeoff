# 会员空间平台 · 价值主张备选三套与取舍分析

为「会员空间平台」（商务会员空间向产业资源连接平台升级）准备三套不同侧重的价值主张，并给出可复算的取舍分析：四维加权矩阵、五个命名情景、两组随机扰动、一条精确翻转点，最后落到一条推荐与执行要点。

交付物是 `deliverables/value-proposition-tradeoff-v1.0.docx`。文档里的每个数字都由 `src/` 下的代码从 `data/` 下的数据文件算出；改分数后重跑，表格与推荐语一起更新，不需要手工同步。

## 目录

| 路径 | 内容 |
| --- | --- |
| `data/propositions.yaml` | 三套主张：主张句、三条支撑点（含可核对指标）、目标人群、承诺过度风险、四维打分与理由 |
| `data/criteria.yaml` | 四维权重、每维三个子判据、扰动参数与稳健性门槛 |
| `src/valueprop/loader.py` | 读取并校验数据文件结构 |
| `src/valueprop/validate.py` | 把三条验收标准写成可执行检查（含边界与反向用例） |
| `src/valueprop/scoring.py` | 维度分、加权总分、命名情景、随机扰动、精确翻转点 |
| `src/valueprop/recommend.py` | 从数字反推推荐语，保证文字不会与矩阵脱节 |
| `src/valueprop/report.py` | 生成 Markdown 版本（与 Word 同源） |
| `src/valueprop/docx_export.py` | 生成 Word 文档 |
| `src/valueprop/build.py` | 一次跑完校验、打分、敏感性、出稿 |
| `out/` | 生成的矩阵 CSV、情景 CSV、敏感性 CSV、汇总 JSON、验收日志、Word 正文的纯文本转写 |
| `tools/verify_docx.py` | 重新打开 Word 文件，断言章节、表格数与排名顺序 |
| `tools/dump_docx.py` | 把 Word 内容转成带表格的纯文本，便于不开 Word 也能逐段核对 |
| `tests/` | 37 个用例，覆盖三条验收标准、边界值与端到端构建 |
| `pyproject.toml` | 包元数据与依赖声明，并让 `pytest` 自动把 `src` 加入导入路径 |
| `conftest.py` | 根级导入路径兜底，未安装包时也能直接跑测试 |

## 运行

依赖 Python 3.11+，第三方仅 `PyYAML`、`python-docx`、`numpy`、`pytest`。

```
python -m pip install -r requirements.txt
python -m pip install -e .
python -m valueprop.build
python tools/verify_docx.py
python tools/dump_docx.py
python -m pytest
```

若不想安装包，跳过 `pip install -e .`，改用 `python -m pytest`（根级 `conftest.py` 会把 `src` 放进导入路径）与 `$env:PYTHONPATH='src'; python -m valueprop.build`。三个 `tools/` 脚本不依赖包导入，直接运行即可。

Windows 下若终端为 GBK 代码页，先设 `PYTHONUTF8=1` 或加 `-X utf8`，否则中文输出会乱码但不影响文件内容。

## 预期输出

`python -m valueprop.build`：

```
artifacts:
  docx = deliverables/value-proposition-tradeoff-v1.0.docx
  markdown = out/value-proposition.md
  markdown_codepoints = <构建时的实测值，见 out/summary.json>
matrix:
  A total 4.20 rank 1
  B total 3.78 rank 2
  C total 3.33 rank 3
sensitivity: flip=0.1786 verdict=stable
validation findings: 0
```

`python -m pytest`：`37 passed`，退出码 0。

`python tools/verify_docx.py`：14 项检查全 PASS，末行 `RESULT | PASS`。

## 口径

- 维度分 = 该维度三个子判据的算术平均，子判据 1–5 分。
- 加权总分 = 维度分与归一化权重的加权和；主口径为打动力 0.35、可兑现度 0.30、差异化 0.20、可证明性 0.15。
- 敏感性：权重在每维上正负 0.05 均匀扰动后归一，子判据正负 1 整数扰动并夹在 1–5，种子 20251205，2000 次抽样，结果可复现。
- 翻转点：把一个维度的权重挪给另一个维度，用解析式 `Δ = 领先幅度 / (源维差距 − 目标维差距)` 求最小可翻转幅度，并检查源权重是否仍在 0.01 以上。
- 稳健性：权重容差内首选第一占比不低于 95%、首选众数排名为 1、翻转幅度不低于 0.05，三条同时满足才记为 `stable`。

## 范围与边界

本仓库只做主张与取舍分析，不含平台代码。主张里提到的会员标签、商机流转、工作台、驾驶舱等能力都是首期交付范围内的模块，本仓库用指标口径的方法描述，不接入真实系统，也不含任何客户数据；示例人群、指标目标值与止损线均为虚构的推演设定。

## 测试与证据

- `out/ac-evidence.log`：逐条 AC 的状态行（AC、检查项、对象、实测、期望、结论）。
- `out/summary.json`：矩阵、情景、敏感性、推荐与校验结果的机器可读汇总。
- `out/docx-content.log`：Word 正文的逐段与逐表转写，用于无 Word 环境核对。
- `evidence/`：本机实跑的原始输出（构建、测试、Word 校验）。