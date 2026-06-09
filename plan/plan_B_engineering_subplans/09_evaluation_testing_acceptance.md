# 子方案 09：评估、测试与验收体系

## 1. 目标

建立方案 B 的工程质量与研究效果评估体系，保证系统不是“能跑一次”，而是能稳定恢复、可审计、可复现，并能证明自进化带来的改进。

| 项 | 内容 |
|---|---|
| 输入 | 代码模块、golden cases、历史事件、genome 版本 |
| 输出 | 测试报告、验收报告、进化前后对比 |
| 成功标准 | 核心闭环端到端通过，且至少展示一次有效自进化 |

## 2. 测试层级

| 层级 | 覆盖内容 | 工具 |
|---|---|---|
| 单元测试 | schema、工具函数、reducer、优化器 | pytest |
| 集成测试 | case 创建、委员会会议、挂起恢复、沙箱执行 | pytest |
| Replay 测试 | 从事件日志恢复黑板、历史 case 重放 | 自定义 runner |
| Golden Case 测试 | 固定样例任务端到端输出 | pytest + fixtures |
| 进化测试 | mutation、candidate genome、评分、晋升 | Evolution Lab |
| 安全测试 | 沙箱路径越界、危险脚本、非法 artifact | pytest |

## 3. Golden Cases 设计

| Case | 目标 | 数据 | 期望 |
|---|---|---|---|
| `golden_minimal_linear` | 验证最小线性混合 | 合成单染料光谱 | 找到接近真值的配比 |
| `golden_missing_data` | 验证补数据流程 | 缺少 B 染料数据 | 生成明确补交请求 |
| `golden_resume_csv` | 验证断点恢复 | 挂起后上传 CSV | 恢复进入建模 |
| `golden_bad_schema` | 验证数据校验 | 缺列 CSV | 保持挂起并说明错误 |
| `golden_sandbox_script` | 验证沙箱 | 合法脚本和危险脚本 | 合法执行，危险拒绝 |
| `golden_genome_prompt_mutation` | 验证自进化 | 重复 schema 错误事件 | 生成 prompt mutation |

## 4. 核心验收指标

| 类别 | 指标 | 验收线 |
|---|---|---:|
| 断点恢复 | 挂起任务恢复成功率 | 100% golden cases |
| 事件溯源 | replay 后黑板一致率 | 100% golden cases |
| 多智能体 | 关键阶段 proposal/critique/decision 完整率 | 100% |
| 数据处理 | 合法 CSV/JSON 标准化成功率 | 100% golden cases |
| 沙箱安全 | 危险路径/危险 import 阻断率 | 100% |
| 配方优化 | synthetic case 配方误差 | 低于设定阈值 |
| 记忆检索 | 相似 case 召回 | top-k 包含目标记忆 |
| 自进化 | mutation replay 后指标改善 | 至少 1 个指标改善 |

## 5. 端到端验收流程

| 步骤 | 验收动作 | 产物 |
|---|---|---|
| 1 | 创建 case：目标 CIE + 染料 A/B/C | `CASE_CREATED` |
| 2 | 委员会生成实验数据需求 | `USER_DATA_REQUESTED` |
| 3 | case 挂起 | `CASE_SUSPENDED` |
| 4 | 上传用户 CSV | `USER_DATA_RECEIVED` |
| 5 | 沙箱解析并标准化数据 | 标准 CSV、日志 |
| 6 | 优化器生成候选配方 | `formula_candidates.json` |
| 7 | Critic 审查并形成最终报告 | `CouncilDecision` |
| 8 | 写入 memory | `MEMORY_WRITTEN` |
| 9 | Observatory 输出进化信号 | `EvolutionSignal` |
| 10 | Evolution Lab 验证 mutation | replay 报告 |

## 6. 可观测性要求

| 日志/报告 | 内容 |
|---|---|
| `case_trace.md` | 用户可读任务过程摘要 |
| `events.jsonl` | 完整事件日志 |
| `tool_calls.jsonl` | 工具调用输入输出摘要 |
| `sandbox_run_report.md` | 沙箱执行详情 |
| `formula_report.md` | 配方结果、误差、置信度 |
| `memory_report.md` | 写入哪些记忆 |
| `evolution_report.md` | mutation 和 replay 对比 |

## 7. 实现步骤

| 步骤 | 工程动作 | 验收 |
|---|---|---|
| 1 | 建立 pytest fixtures 和 synthetic data | 测试数据可复用 |
| 2 | 为 schema/reducer/tool 写单测 | 基础测试通过 |
| 3 | 写挂起恢复集成测试 | 恢复流程通过 |
| 4 | 写沙箱安全测试 | 危险脚本被拒绝 |
| 5 | 写配方优化 synthetic 测试 | 找到真值附近候选 |
| 6 | 写 genome replay 测试 | mutation 能被评分 |
| 7 | 生成验收报告模板 | 一键输出报告 |

## 8. 最小验收定义

MVP 完成需要满足：

| 模块 | MVP 标准 |
|---|---|
| 黑板事件 | case 可创建、挂起、恢复、replay |
| 委员会 | 至少 Chair、Experiment、Critic、Data、Memory 五个角色跑通 |
| 数据 | CSV 标准化和错误提示可用 |
| 沙箱 | 能安全执行一个解析脚本 |
| 优化 | synthetic 数据能输出候选配方 |
| 记忆 | case summary 和脚本 memory 可写入 |
| 自进化 | 至少完成 prompt/config mutation 的生成和 replay 评估 |

