# 方案 B：基于多智能体委员会与元进化 harness 的开放式自进化系统

## 1. 方案定位

本方案优先突出智能体研究创新性，强调多智能体之间的讨论、质询、反思和元进化能力。系统不把流程完全固定为线性状态图，而是采用“任务黑板 + 多智能体委员会 + 事件溯源 + harness genome”的架构。每次任务运行都会留下事件、决策、代码、数据和结果，并由元进化智能体周期性改写系统的能力配置。

| 维度 | 设计选择 | 原因 |
|---|---|---|
| 核心目标 | 强化自进化创新点和多智能体协作表现 | 更适合作为“智能体领域”特色方案 |
| 编排方式 | AutoGen/CrewAI 风格群组对话 + 自定义事件黑板 | 允许多个专家对实验方案和结果进行辩论 |
| 自进化策略 | Harness Genome：把 prompt、agent roster、tool policy、memory policy 配置化并迭代 | 自进化对象更完整，创新表达更强 |
| 断点恢复 | 事件溯源 Event Sourcing + Blackboard Snapshot | 能恢复任意任务阶段，同时保留完整决策历史 |
| 适合场景 | 强调论文创新、演示多智能体推理与自改进 | 复杂度高于方案 A，但研究味更足 |

## 2. 总体架构

方案 B 将系统视为一个持续演化的智能体组织。每个任务是一个 case，每个 case 在共享黑板上推进。智能体通过读取黑板、写入提案、相互审查来完成任务。

| 模块 | 说明 |
|---|---|
| Case Blackboard | 每个任务的共享状态空间，保存目标、数据缺口、实验计划、用户反馈、分析结果 |
| Agent Council | 多智能体委员会，负责提出、审查、反驳和合并方案 |
| Event Store | 事件溯源日志，记录所有输入、输出、工具调用、代码生成、状态变更 |
| Harness Genome | 可进化配置集合，包括智能体角色、prompt、工具策略、记忆权重、路由规则 |
| Memory Observatory | 记忆观测站，分析跨任务表现，发现长期模式 |
| Evolution Lab | 进化实验室，对候选 harness 变体进行 replay 测试和 A/B 对照 |
| Sandbox Workspace | 安全执行智能体生成的数据清洗、拟合和可视化脚本 |
| Knowledge RAG | 面向化学知识、用户补充知识、历史案例和代码记忆的检索系统 |

建议目录结构：

| 路径 | 作用 |
|---|---|
| `src/council/` | 多智能体委员会调度、发言规则、投票机制 |
| `src/blackboard/` | 任务黑板、事件模型、状态快照 |
| `src/genome/` | harness genome 配置、版本、变异、回滚 |
| `src/agents/` | 各角色智能体 |
| `src/agents/prompts/` | 可进化 prompt 模板 |
| `src/tools/` | 实验、文件、数据、优化、沙箱工具 |
| `src/skills/` | 领域技能包 |
| `src/memory/observatory.py` | 记忆分析与模式发现 |
| `src/evolution/lab.py` | 进化候选验证、replay 和评分 |
| `cases/{case_id}/blackboard.json` | 当前任务黑板快照 |
| `cases/{case_id}/events.jsonl` | 事件溯源日志 |
| `cases/{case_id}/artifacts/` | 数据、脚本、报告、图表 |
| `genomes/{version}/genome.yaml` | 某一版本 harness 配置 |
| `memories/` | 长期记忆与向量索引 |

## 3. 智能体委员会设计

本方案设计 7 个智能体。每个智能体都能在黑板上提交结构化消息，委员会按阶段召集对应角色。

| 智能体 | 角色定位 | 主要输出 | 是否常驻 |
|---|---|---|---|
| Chair Agent | 委员会主席，控制会议议程和结论合并 | 阶段决议、下一步任务 | 常驻 |
| Chemical PI Agent | 化学课题负责人 | 化学假设、实验约束、风险判断 | 常驻 |
| Spectral Modeling Agent | 光谱建模专家 | 光谱处理方法、CIE 计算、拟合模型 | 按需 |
| Experiment Strategist Agent | 实验策略专家 | 最小实验矩阵、补充数据请求 | 常驻 |
| Data Engineering Agent | 数据工程专家 | 数据 schema、清洗脚本、沙箱执行计划 | 按需 |
| Critic Agent | 反方审查者 | 反驳意见、漏洞清单、置信度校准 | 常驻 |
| Memory & Evolution Agent | 记忆与元进化专家 | 记忆摘要、进化建议、genome 变体 | 常驻 |

委员会协作机制：

| 机制 | 说明 |
|---|---|
| Proposal | 任一专家提交实验设计、数据处理或配方推荐提案 |
| Critique | Critic Agent 必须指出潜在错误、缺数据项和不可复现实验步骤 |
| Vote | Chair Agent 汇总多个提案，按证据强度、成本、风险、历史成功率评分 |
| Merge | 合并为一个对用户可执行的实验请求或最终配方 |
| Reflection | 每个阶段结束后 Memory & Evolution Agent 写入反思记忆 |

## 4. Harness Genome 自进化设计

方案 B 的创新重点是把 harness 抽象为可演化的 genome。系统不是直接“改代码”，而是优先演化配置化基因；必要时再生成代码补丁。

`genome.yaml` 示例结构：

```yaml
version: 0.1.0
agents:
  chair:
    prompt_template: prompts/chair_v1.md
    decision_policy: weighted_vote
  experiment_strategist:
    prompt_template: prompts/experiment_strategist_v1.md
    default_concentration_range: [0.1, 0.9]
    default_step: 0.1
tools:
  mixture_optimizer:
    algorithm_priority: [grid_search, least_squares, bayesian]
memory:
  retrieval_top_k: 8
  episodic_weight: 0.4
  procedural_weight: 0.3
  semantic_weight: 0.3
evolution:
  min_cases_for_mutation: 3
  replay_required: true
  auto_promote_threshold: 0.82
```

可进化对象：

| Genome 区域 | 可演化内容 | 示例 |
|---|---|---|
| `agents` | 智能体角色启用、prompt 模板、发言顺序 | 如果 Critic 多次发现数据缺口，则提前召集 Data Engineering Agent |
| `tools` | 工具选择优先级、参数范围、失败重试策略 | 相似任务中贝叶斯优化表现更好，则提高其优先级 |
| `skills` | 实验模板、默认浓度范围、偏振参数处理方式 | 对某类染料默认扩大浓度梯度 |
| `memory` | 检索权重、保留策略、摘要粒度 | 失败案例对实验设计阶段权重提高 |
| `council` | 投票机制、通过阈值、反驳轮数 | 高风险任务要求两轮 critique |
| `reporting` | 用户实验请求格式、最终报告结构 | 固定 CSV schema 输出方式 |

元进化闭环：

| 步骤 | 说明 |
|---|---|
| 1 | Memory Observatory 汇总最近 N 个 case 的事件日志和结果指标 |
| 2 | Memory & Evolution Agent 识别可改进模式，例如用户反复补数据、拟合失败、脚本报错 |
| 3 | 生成一个或多个 `GenomeMutation`，每个包含修改点、证据、预期收益 |
| 4 | Evolution Lab 使用历史 case replay 测试候选 genome |
| 5 | 对比当前 genome 与候选 genome 的任务评分、恢复评分、结果误差、用户交互次数 |
| 6 | 达到阈值则自动提升为新版本；未达到则保存为失败进化记忆 |
| 7 | 所有 genome 版本可回滚，并保留进化谱系 |

## 5. 事件溯源与断点恢复

方案 B 不只保存“当前状态”，而是保存每一步事件。因此即便状态快照损坏，也可以通过事件重放恢复。

| 事件类型 | 示例字段 | 说明 |
|---|---|---|
| `CASE_CREATED` | `target_cie`, `dyes`, `knowledge_refs` | 新任务创建 |
| `AGENT_PROPOSAL_ADDED` | `agent_id`, `proposal_type`, `content`, `evidence_refs` | 智能体提交提案 |
| `CRITIQUE_ADDED` | `critic_id`, `issues`, `severity` | 审查意见 |
| `USER_DATA_REQUESTED` | `schema`, `instructions`, `missing_items` | 向用户请求实验数据 |
| `CASE_SUSPENDED` | `reason`, `resume_token`, `snapshot_hash` | 任务挂起 |
| `USER_DATA_RECEIVED` | `artifact_paths`, `checksum`, `format` | 用户补交数据 |
| `SANDBOX_SCRIPT_GENERATED` | `script_path`, `purpose`, `input_refs` | 生成处理脚本 |
| `SANDBOX_RUN_COMPLETED` | `stdout`, `stderr`, `output_refs`, `status` | 脚本执行结果 |
| `FORMULA_RECOMMENDED` | `candidates`, `error_metrics`, `confidence` | 输出候选浓度和比例 |
| `MEMORY_WRITTEN` | `memory_ids`, `tags`, `quality_score` | 记忆沉淀 |
| `GENOME_MUTATION_PROPOSED` | `mutation_id`, `diff`, `evidence` | 自进化提案 |
| `GENOME_PROMOTED` | `old_version`, `new_version`, `replay_score` | harness 进化成功 |

恢复流程：

| 步骤 | 说明 |
|---|---|
| 1 | 用户提供 `case_id` 或系统根据最近挂起 case 自动匹配 |
| 2 | 读取 `blackboard.json` 快照 |
| 3 | 校验快照 hash 与 `events.jsonl` 尾部事件是否一致 |
| 4 | 如果一致，直接从挂起阶段继续 |
| 5 | 如果不一致，从事件日志 replay 生成新快照 |
| 6 | 对用户新数据触发 `USER_DATA_RECEIVED` 事件 |
| 7 | 委员会进入数据校验与分析会议 |

## 6. 任务流程

| 阶段 | 委员会行为 | 用户可见产物 |
|---|---|---|
| 任务接收 | Chair 标准化目标，Chemical PI 判断化学边界 | 任务摘要 |
| 知识检索 | Memory & Evolution Agent 检索相似 case，RAG 检索补充知识 | 系统内部引用 |
| 初始讨论 | Chemical PI、Experiment Strategist、Spectral Modeling 分别提交方案 | 内部提案 |
| 反方审查 | Critic 指出缺失变量、实验不可行点、数据格式风险 | 内部审查 |
| 合并实验计划 | Chair 根据投票生成最小实验请求 | 用户实验待办 |
| 挂起等待 | 写入 `CASE_SUSPENDED`，返回 resume token | 清晰的数据提交格式 |
| 用户恢复 | 校验新数据并写入事件 | 数据接收确认 |
| 数据处理 | Data Engineering 生成沙箱脚本，Spectral Modeling 分析结果 | 数据质量报告 |
| 配方辩论 | 多个智能体提出候选浓度比例，Critic 校准置信度 | 候选配方 |
| 结束或迭代 | 若误差不足则请求下一轮实验，否则输出最终结果 | 最终报告或新实验请求 |
| 记忆与进化 | 写入 case memory，触发 genome mutation 评估 | 内部进化日志 |

## 7. Skills 设计

| Skill | 用途 | 触发智能体 |
|---|---|---|
| `chemical_constraint_mapping` | 将用户输入染料转为实验约束和风险清单 | Chemical PI |
| `minimal_experiment_matrix` | 根据数据缺口生成最小实验矩阵 | Experiment Strategist |
| `cie_target_reasoning` | 解释目标 CIE 对光谱形状的要求 | Spectral Modeling |
| `uv_vis_processing` | UV/Vis 数据预处理、插值、异常值检测 | Data Engineering |
| `polarization_condition_handling` | 处理偏振角、偏振态、测量条件差异 | Spectral Modeling |
| `mixture_formula_search` | 搜索染料浓度与比例 | Spectral Modeling |
| `case_reflection` | 将 case 转化为可复用经验 | Memory & Evolution |
| `genome_mutation_design` | 设计 harness genome 变异 | Memory & Evolution |

## 8. Tools 设计

| Tool | 功能 | 关键约束 |
|---|---|---|
| `blackboard_tool` | 读写任务黑板 | 所有写入必须形成事件 |
| `event_store_tool` | 追加事件、replay 事件 | 事件不可修改，只能追加 |
| `artifact_tool` | 管理数据、脚本、图表、报告 | 每个 artifact 保存 checksum |
| `schema_negotiator_tool` | 为用户生成数据格式要求 | CSV/JSON 均可，但必须明确单位 |
| `sandbox_python_tool` | 执行生成脚本 | 只允许访问当前 case 工作区 |
| `spectrum_math_tool` | 光谱计算、CIE 转换、误差计算 | 输出必须带参数和单位 |
| `optimizer_tool` | 搜索浓度与比例 | 保留完整搜索配置 |
| `rag_tool` | 检索知识和历史 case | 返回来源和相似度 |
| `genome_tool` | 读取、比较、生成 genome 变体 | 不允许无 replay 直接提升版本 |
| `replay_eval_tool` | 用历史 case 测试新 genome | 形成可比较评分 |

## 9. Memory Observatory

Memory Observatory 是本方案区别于普通 RAG 系统的关键模块。它不是只做向量检索，而是主动观察任务群体中的模式。

| 分析对象 | 输出 |
|---|---|
| 用户补交次数 | 判断实验请求是否一次性说清楚 |
| 数据 schema 错误率 | 优化数据格式模板 |
| 沙箱脚本失败率 | 提炼更稳定的数据处理代码模式 |
| 拟合误差分布 | 判断默认优化器和浓度范围是否合适 |
| 相似 case 召回命中率 | 调整 RAG 权重 |
| Critic 发现问题类型 | 改进委员会发言顺序和审查 checklist |
| genome 版本表现 | 决定是否回滚或继续变异 |

记忆评分建议：

| 指标 | 说明 |
|---|---|
| `case_success_score` | 最终是否达到 CIE 误差阈值 |
| `interaction_efficiency` | 用户补交轮数越少越好 |
| `data_quality_score` | 数据完整性、单位一致性、重复实验质量 |
| `script_reuse_score` | 本次脚本是否可复用于类似任务 |
| `evolution_value_score` | 是否提供明确 harness 改进信号 |

## 10. 染料配比求解路线

方案 B 允许多个模型候选并行提出，再由委员会合并。

| 模型路线 | 说明 | 适用条件 |
|---|---|---|
| 线性吸收混合 | Beer-Lambert 近似，工程简单 | 初始数据少、单染料光谱完整 |
| 经验响应面 | 使用历史 case 拟合浓度到 CIE 的映射 | 已积累足够相似任务 |
| 约束优化 | 以 CIE 误差和浓度可行为目标函数 | 多染料组合搜索 |
| 主动实验设计 | 根据不确定性建议下一轮最有价值实验 | 当前结果接近但未达标 |
| 集成推荐 | 多模型候选加权投票 | 历史记忆充足时 |

最终推荐格式：

| 字段 | 说明 |
|---|---|
| `candidate_id` | 候选配方编号 |
| `dye_concentrations` | 每种染料浓度，单位 mg/ml |
| `mixing_ratio` | 归一化比例 |
| `predicted_cie` | 预测 CIE 坐标 |
| `target_cie_error` | 与目标 CIE 的误差 |
| `confidence` | 置信度 |
| `required_validation` | 是否建议做验证实验 |
| `evidence` | 使用的数据、模型、历史案例 |

## 11. 沙箱数据处理与代码记忆

用户反馈数据格式不固定，因此 Data Engineering Agent 需要先生成数据适配脚本。所有脚本都作为 procedural memory 保存。

| 步骤 | 说明 |
|---|---|
| 1 | 根据用户上传文件识别格式、列名和单位 |
| 2 | 生成 `parse_and_validate.py`，统一转换为标准内部 schema |
| 3 | 生成 `fit_mixture_model.py`，完成光谱拟合与配方搜索 |
| 4 | 在 case 沙箱中执行脚本 |
| 5 | 保存 stdout、stderr、输入输出 checksum |
| 6 | 如果脚本成功且可泛化，Memory & Evolution Agent 将其摘要为 procedural memory |
| 7 | 如果脚本失败，失败原因进入 Reflective Memory，并影响下一次代码生成 |

脚本记忆字段：

| 字段 | 说明 |
|---|---|
| `script_path` | 脚本实际路径 |
| `purpose` | 清洗、拟合、可视化或校验 |
| `input_schema` | 输入数据结构 |
| `output_schema` | 输出结构 |
| `dependencies` | 使用的 Python 包 |
| `success_cases` | 成功应用过的 case |
| `failure_modes` | 已知失败条件 |
| `reuse_instruction` | 下一次如何复用 |

## 12. 验收指标

| 类别 | 指标 | 目标 |
|---|---|---|
| 多智能体协作 | 至少 5 个智能体参与委员会流程 | 提案、反驳、投票、合并均有记录 |
| 自进化创新 | Harness Genome 可被自动生成变体并 replay 评估 | 至少完成 1 次 genome 晋升 |
| 断点恢复 | 事件日志可 replay，挂起任务可恢复 | 支持快照恢复和事件重放恢复 |
| 数据处理 | 用户 CSV/JSON 均可进入标准 schema | 错误数据能生成补交说明 |
| 沙箱代码记忆 | 每次生成脚本都保存为 artifact 和 procedural memory | 可在相似任务中被检索 |
| 配方输出 | 输出多组候选浓度与比例 | 带误差、置信度、证据来源 |
| 论文表达 | 能展示自进化前后对比 | 用户补交轮数、拟合误差或脚本失败率有改进 |

## 13. 实施里程碑

| 阶段 | 时间建议 | 交付物 |
|---|---:|---|
| M1：黑板与事件系统 | 1 周 | `CaseBlackboard`、`EventStore`、snapshot/replay |
| M2：委员会编排 | 1-2 周 | 7 个智能体、提案/审查/投票/合并机制 |
| M3：实验与数据闭环 | 1 周 | 实验请求、用户挂起、恢复、数据 schema |
| M4：沙箱与配方求解 | 1-2 周 | 脚本生成、CIE 计算、优化器、多候选推荐 |
| M5：Memory Observatory | 1 周 | case 评分、模式发现、脚本记忆 |
| M6：Harness Genome | 1-2 周 | genome 配置、mutation、replay eval、版本晋升 |
| M7：演示与评估 | 1 周 | 端到端 case、进化前后对照报告 |

## 14. 风险与应对

| 风险 | 表现 | 应对 |
|---|---|---|
| 编排复杂度偏高 | 多智能体讨论成本大，输出冗长 | Chair Agent 强制结构化提案和轮数限制 |
| 自进化验证成本高 | 每次 genome 变体都要 replay | 先使用小型 golden cases，再扩展完整评估集 |
| 委员会结论不稳定 | 多专家意见冲突 | 引入加权投票和 Critic 必答 checklist |
| 事件日志膨胀 | 长任务产生大量事件 | 定期生成 snapshot，长期记忆只保存摘要和关键 artifact |
| 化学准确性依赖数据 | 没有足够实验数据时推荐不可靠 | 明确置信度，必要时只输出下一轮实验请求 |
| 自动改代码风险 | 进化补丁破坏系统 | 初期只演化 genome 配置；代码补丁必须人工确认或严格测试 |

## 15. 推荐结论

如果后续目标更偏智能体研究创新、论文亮点和系统演示，优先选择方案 B。它把“自进化”具体化为 Harness Genome 的版本演化、候选变异、历史 case replay 和进化谱系，比单纯记忆检索更有辨识度。不过它的工程复杂度明显高于方案 A，建议先做最小可运行委员会，再逐步打开 genome 变异范围。
