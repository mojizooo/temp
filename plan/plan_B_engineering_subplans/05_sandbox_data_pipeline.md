# 子方案 05：数据沙箱处理流水线与代码记忆

## 1. 目标

实现用户反馈数据的安全处理流水线。智能体可以在受控沙箱内生成、保存和执行数据解析/清洗/拟合脚本；所有脚本、输入、输出和日志都作为 artifact 与 procedural memory 保存。

| 项 | 内容 |
|---|---|
| 输入 | 用户上传 CSV/JSON、Data Engineering Agent 的处理计划 |
| 输出 | 标准化数据表、处理脚本、执行日志、数据质量报告 |
| 成功标准 | 任意一次数据处理都可复现、可追踪、可作为记忆复用 |

## 2. 沙箱目录结构

```text
cases/{case_id}/artifacts/
  raw/
    user_upload_001.csv
  scripts/
    parse_and_validate_001.py
    preprocess_spectrum_001.py
    fit_mixture_001.py
  normalized/
    measurements_standard.csv
  outputs/
    fit_result.json
    formula_candidates.json
    quality_report.md
  logs/
    sandbox_run_001_stdout.txt
    sandbox_run_001_stderr.txt
```

## 3. 安全边界

| 规则 | 要求 |
|---|---|
| 路径限制 | 脚本只能读写 `cases/{case_id}/artifacts/` |
| 网络限制 | 数据处理脚本默认禁止联网 |
| 依赖限制 | 只允许白名单包，如 pandas、numpy、scipy |
| 文件删除 | 禁止脚本删除原始用户数据 |
| 超时限制 | 每次执行设置超时时间 |
| 输出登记 | 新产物必须注册 artifact |
| 日志保存 | stdout/stderr 必须保存 |

## 4. 数据流水线

| 阶段 | 脚本 | 作用 |
|---|---|---|
| 格式识别 | `detect_format.py` 或内置工具 | 判断 CSV/JSON、列名、单位 |
| 解析校验 | `parse_and_validate.py` | 转为标准内部 schema |
| 光谱预处理 | `preprocess_spectrum.py` | 插值、平滑、基线校正、异常值处理 |
| 建模输入生成 | `build_model_input.py` | 生成优化器可用矩阵 |
| 拟合与搜索 | `fit_mixture.py` | 生成候选浓度与比例 |
| 报告生成 | `build_quality_report.py` | 输出数据质量和模型质量摘要 |

## 5. 标准内部数据表

| 字段 | 类型 | 说明 |
|---|---|---|
| `case_id` | str | 任务编号 |
| `dye_id` | str | 染料编号 |
| `concentration_mg_ml` | float | 浓度 |
| `wavelength_nm` | float | 波长 |
| `absorbance` | float | 吸光度 |
| `polarization_angle_deg` | float/null | 偏振角 |
| `replicate_id` | str/null | 重复编号 |
| `source_artifact_id` | str | 来源文件 |

## 6. 脚本生成要求

Data Engineering Agent 生成脚本前，必须输出 `ScriptPlan`：

| 字段 | 说明 |
|---|---|
| `purpose` | 脚本目的 |
| `input_artifact_ids` | 输入文件 |
| `expected_output_files` | 预期输出 |
| `allowed_imports` | 允许导入的包 |
| `validation_checks` | 脚本内必须执行的校验 |
| `failure_handling` | 失败时如何输出错误 |

## 7. 代码记忆

每个成功脚本写入 procedural memory：

| 字段 | 说明 |
|---|---|
| `script_id` | 脚本 artifact id |
| `script_summary` | 功能摘要 |
| `input_schema` | 输入格式 |
| `output_schema` | 输出格式 |
| `success_context` | 哪类 case 成功使用 |
| `reusable_blocks` | 可复用函数摘要 |
| `known_limitations` | 局限 |
| `quality_score` | 复用价值评分 |

## 8. 实现步骤

| 步骤 | 工程动作 | 验收 |
|---|---|---|
| 1 | 实现 sandbox workspace 管理 | 自动创建 raw/scripts/outputs/logs |
| 2 | 实现脚本静态扫描 | 禁止危险 import 和路径越界 |
| 3 | 实现受限执行器 | 超时、日志、退出码可记录 |
| 4 | 实现标准数据 schema 转换 | CSV/JSON 转统一表 |
| 5 | 实现 artifact 注册 | 所有输入输出可追踪 |
| 6 | 实现脚本记忆写入 | 成功脚本能被 RAG 检索 |

## 9. 测试验收

| 测试 | 验收标准 |
|---|---|
| 合法 CSV | 生成标准数据表 |
| 非法列名 | 输出清晰错误报告 |
| 路径越界脚本 | 静态扫描拒绝执行 |
| 超时脚本 | 被终止并保存日志 |
| 脚本记忆 | 成功脚本进入 procedural memory |

