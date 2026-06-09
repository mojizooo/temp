# 方案 A：基于 LangGraph 状态机的稳健闭环自进化多智能体系统

## 1. 方案定位

本方案优先保证工程可控性、断点恢复能力、实验闭环稳定性与可验证自进化。系统以 LangGraph 风格的有向状态图作为主 harness，将多智能体编排、用户异步反馈、实验数据处理、记忆沉淀、RAG 检索与自进化补丁纳入统一状态机。

| 维度 | 设计选择 | 原因 |
|---|---|---|
| 核心目标 | 稳健完成偏振光/染料配比任务闭环 | 需求强调异步实验反馈、断点恢复、本地记忆和可靠处理 |
| 编排方式 | LangGraph 状态机 + 明确节点转移 | 易持久化、易恢复、易测试，适合人类参与的长流程 |
| 自进化策略 | 受控自进化：先生成进化提案，再测试，通过后合入 harness | 避免智能体随意改框架导致不可复现或失控 |
| 数据处理方式 | 生成沙箱脚本，执行后将脚本、输入、输出、日志全部入库 | 满足“代码文件也作为记忆保存”的要求 |
| 适合场景 | 工程实现、论文原型、长期实验任务管理 | 比较稳，后续落地风险低 |

## 2. 总体架构

系统分为五层：交互层、编排层、智能体层、能力组件层、持久化层。

| 层级 | 模块 | 主要职责 |
|---|---|---|
| 交互层 | CLI/Web/API 入口 | 接收目标 CIE 坐标、染料列表、补充知识、用户反馈数据 |
| 编排层 | Graph Harness | 维护任务状态、节点路由、断点恢复、人工等待、失败重试 |
| 智能体层 | 6 个专职智能体 | 负责任务理解、实验设计、数据分析、记忆管理、自进化和质量审查 |
| 能力组件层 | skills/tools/memory/RAG/sandbox | 提供领域技能、数据工具、检索、代码执行和记忆写入能力 |
| 持久化层 | SQLite + 文件系统 + 向量库 | 保存任务、运行、消息、记忆、脚本、数据、进化记录 |

建议采用如下目录结构：

| 路径 | 作用 |
|---|---|
| `src/harness/graph.py` | LangGraph 主状态机定义 |
| `src/harness/state.py` | Pydantic 状态对象、任务对象、断点对象 |
| `src/agents/` | 各智能体实现 |
| `src/skills/` | 化学、光谱、实验设计、拟合等领域技能 |
| `src/tools/` | 文件、数据清洗、光谱拟合、CIE 计算、沙箱执行工具 |
| `src/memory/` | 记忆写入、检索、聚类、评价与压缩 |
| `src/rag/` | 文献/知识库导入、分块、索引与引用 |
| `src/evolution/` | 自进化提案、补丁生成、测试验证、回滚 |
| `workspace/tasks/{task_id}/` | 每个任务的本地工作区 |
| `workspace/tasks/{task_id}/data/` | 用户上传的实验数据 |
| `workspace/tasks/{task_id}/scripts/` | 智能体生成的数据处理脚本 |
| `workspace/tasks/{task_id}/outputs/` | 拟合结果、推荐配比、报告 |
| `workspace/memory/` | 长期记忆、经验总结、失败案例 |
| `workspace/evolution/` | harness 修改提案、diff、验证日志 |
| `db/app.sqlite` | 任务状态、运行状态、检查点、审计日志 |
| `db/vector_store/` | RAG 与经验记忆向量索引 |

## 3. 智能体设计

本方案设计 6 个智能体，数量适中：既能覆盖需求中的关键职责，又不会造成编排复杂度失控。

| 智能体 | 输入 | 输出 | 核心职责 |
|---|---|---|---|
| Orchestrator Agent | 用户请求、当前状态、其他智能体结果 | 下一步路由、用户问题、最终报告 | 作为主控，维护任务阶段，决定是否等待用户、继续分析或结束 |
| Chemistry Domain Agent | 染料列表、CIE 目标、补充知识、RAG 结果 | 化学约束、候选实验假设 | 理解染料配比、浓度范围、偏振光合成和实验边界 |
| Experiment Planner Agent | 目标、历史经验、现有数据缺口 | 实验需求清单、数据格式要求 | 告诉用户需要哪些实验数据，例如浓度梯度、波长范围、偏振条件 |
| Data Analyst Agent | 用户数据、生成脚本、历史拟合策略 | 清洗结果、模型参数、推荐比例 | 处理 UV/吸收/透射/偏振数据，计算与目标 CIE 的距离 |
| Memory Curator Agent | 运行日志、实验结果、脚本、失败案例 | 结构化记忆、经验摘要、检索标签 | 将每次运行沉淀为可检索经验，并评估哪些经验值得长期保存 |
| Evolution Engineer Agent | 记忆分析、失败模式、质量指标 | harness 改进提案、补丁、测试 | 根据记忆修改 prompt、技能、工具参数、路由策略或实验设计模板 |
| QA/Safety Agent | 计划、脚本、结果、进化补丁 | 风险检查、验收意见、回滚建议 | 审查实验请求是否明确、脚本是否安全、结果是否可复现 |

说明：QA/Safety Agent 可以作为图中的固定审查节点，不一定每一步都调用大模型；部分规则可用确定性校验实现，从而降低成本。

## 4. 状态机流程

核心流程采用“任务理解 -> 记忆检索 -> 实验设计 -> 等待用户 -> 数据处理 -> 配方推荐 -> 记忆沉淀 -> 自进化评估”的循环。

| 阶段 | 状态节点 | 触发条件 | 产物 | 下一步 |
|---|---|---|---|---|
| 1 | `parse_task` | 新任务进入 | 标准化任务对象 | `retrieve_context` |
| 2 | `retrieve_context` | 已有任务对象 | RAG 知识、历史记忆、相似案例 | `domain_reasoning` |
| 3 | `domain_reasoning` | 获得上下文 | 化学约束、可行浓度范围、风险点 | `plan_experiment` |
| 4 | `plan_experiment` | 数据不足或需要新实验 | 实验需求清单、数据 schema | `human_wait` |
| 5 | `human_wait` | 需要用户补实验数据 | 挂起检查点、用户待办 | 等待 `resume_task` |
| 6 | `validate_user_data` | 用户上传数据 | 数据完整性检查报告 | `analyze_data` 或回到 `human_wait` |
| 7 | `analyze_data` | 数据可用 | 沙箱脚本、拟合结果、误差指标 | `recommend_formula` |
| 8 | `recommend_formula` | 拟合完成 | 浓度与比例候选、置信度 | `qa_review` |
| 9 | `qa_review` | 有推荐结果 | 质量审查、是否满足误差阈值 | 满足则 `finalize`，否则回到 `plan_experiment` |
| 10 | `finalize` | 结果达标 | 最终配方报告 | `write_memory` |
| 11 | `write_memory` | 阶段结束或任务结束 | 结构化记忆、脚本记忆、经验摘要 | `evolution_check` |
| 12 | `evolution_check` | 记忆写入完成 | 进化评分、改进提案 | 结束或进入 `apply_evolution` |
| 13 | `apply_evolution` | 提案通过阈值和测试 | harness 补丁、版本记录 | 结束 |

## 5. 断点恢复设计

断点恢复是本方案的核心工程能力。每个任务都维护一个可序列化状态对象，并在每个节点结束后保存检查点。

| 对象 | 字段示例 | 用途 |
|---|---|---|
| `TaskState` | `task_id`, `target_cie`, `dyes`, `knowledge_refs`, `phase` | 保存用户任务整体状态 |
| `RunCheckpoint` | `run_id`, `node_name`, `input_hash`, `output_hash`, `created_at` | 恢复到最近稳定节点 |
| `HumanAwaitingRequest` | `request_id`, `required_schema`, `instructions`, `deadline_optional` | 明确告诉用户需要补什么数据 |
| `DataArtifact` | `artifact_id`, `path`, `format`, `checksum`, `validated` | 跟踪用户上传数据 |
| `ScriptArtifact` | `script_id`, `path`, `purpose`, `input_files`, `output_files`, `status` | 记录智能体生成的数据处理代码 |
| `DecisionTrace` | `agent`, `reasoning_summary`, `evidence_refs`, `confidence` | 支持审计与后续记忆学习 |

恢复流程如下：

| 步骤 | 处理逻辑 |
|---|---|
| 1 | 用户使用 `task_id` 或系统自动匹配最近挂起任务 |
| 2 | 读取 `TaskState` 与最近 `RunCheckpoint` |
| 3 | 校验用户新交付数据是否匹配上一次 `HumanAwaitingRequest.required_schema` |
| 4 | 如果数据不完整，生成差异说明并继续挂起 |
| 5 | 如果数据完整，从 `validate_user_data` 节点继续运行 |
| 6 | 每次恢复都写入 `resume_event`，用于评估等待时间、数据缺口和实验设计质量 |

## 6. Skills 设计

| Skill | 说明 | 输入 | 输出 |
|---|---|---|---|
| `cie_colorimetry_skill` | CIE 坐标、光谱到颜色空间转换 | 光谱数据、照明体、观察者角度 | CIE XYZ、xy、误差 |
| `dye_mixture_skill` | 染料混合建模 | 单染料光谱、浓度序列、目标 CIE | 初始配比候选 |
| `polarized_light_skill` | 处理偏振条件 | 偏振角、透射/吸收数据 | 偏振相关修正量 |
| `experiment_design_skill` | 实验数据需求生成 | 染料数量、浓度范围、历史经验 | 实验矩阵与数据格式 |
| `spectral_fitting_skill` | 光谱拟合和优化 | UV/Vis 数据、目标函数 | 拟合参数、误差 |
| `data_schema_skill` | 用户数据格式约束 | 当前任务缺口 | JSON/CSV schema |
| `reporting_skill` | 输出实验方案和最终配方 | 全部状态与结果 | 用户可读报告 |

## 7. Tools 设计

| Tool | 类型 | 功能 |
|---|---|---|
| `file_tool` | 本地文件 | 读取、写入、校验任务工作区文件 |
| `csv_json_validator` | 数据校验 | 检查用户数据列名、单位、范围、缺失值 |
| `spectrum_processor` | 科学计算 | 插值、平滑、基线校正、归一化 |
| `cie_calculator` | 科学计算 | 将光谱转换到 CIE 坐标并计算 Delta E 或 xy 距离 |
| `mixture_optimizer` | 优化工具 | 非线性最小二乘、网格搜索、贝叶斯优化候选 |
| `sandbox_runner` | 安全执行 | 在受限目录运行智能体生成的数据处理脚本 |
| `rag_retriever` | 检索 | 检索补充知识、历史经验和代码片段 |
| `memory_writer` | 记忆 | 写入 episodic/procedural/semantic memory |
| `patch_validator` | 自进化 | 对 harness 补丁运行静态检查、单测和回滚准备 |

## 8. Memory 与 RAG 设计

记忆分为四类，全部本地储存。RAG 同时检索外部知识和内部经验。

| 记忆类型 | 内容 | 存储位置 | 检索用途 |
|---|---|---|---|
| Episodic Memory | 每次任务的输入、过程、用户等待、最终结果 | SQLite + JSONL | 找相似任务、复盘决策 |
| Semantic Memory | 染料、CIE、偏振光、实验常识摘要 | 向量库 + Markdown | 支持领域推理 |
| Procedural Memory | 成功的数据处理脚本、拟合流程、实验模板 | 文件系统 + 向量索引 | 复用处理代码和工作流 |
| Reflective Memory | 失败原因、改进建议、进化提案效果 | SQLite + Markdown | 驱动自进化 |

每次任务结束后，Memory Curator Agent 生成如下结构：

| 字段 | 示例 |
|---|---|
| `task_signature` | 目标 CIE + 染料集合 + 数据类型 |
| `successful_steps` | 哪些实验设计和拟合方法有效 |
| `failed_steps` | 哪些浓度范围、数据格式或算法失败 |
| `user_data_quality` | 数据是否缺列、是否单位不一致 |
| `formula_candidates` | 推荐浓度与比例 |
| `script_refs` | 本次生成和执行过的脚本路径 |
| `evolution_signal` | 是否需要修改 harness、prompt、skill 或 tool |

## 9. 自进化机制

本方案的自进化不是简单“保存对话”，而是把运行经验转化为可验证的 harness 改进。

| 自进化对象 | 可修改内容 | 修改方式 | 安全约束 |
|---|---|---|---|
| Prompt 模板 | 实验提问模板、数据 schema 模板、审查提示词 | 自动生成 patch | 通过 prompt snapshot 测试 |
| Skill 参数 | 默认浓度梯度、波长范围、拟合算法优先级 | 修改 YAML 配置 | 必须有实验记忆证据 |
| Tool 策略 | 优化器选择、插值方式、异常值处理 | 修改配置或工具 wrapper | 必须跑回归样例 |
| RAG 策略 | 检索 top_k、记忆权重、相似度阈值 | 修改 retrieval policy | 评估命中率和噪声率 |
| Graph 路由 | 何时追加实验、何时终止、何时人工确认 | 修改受控路由规则 | 禁止无测试直接改核心图 |

进化流程：

| 步骤 | 说明 |
|---|---|
| 1 | Memory Curator 从多次任务中汇总失败模式和成功模式 |
| 2 | Evolution Engineer 生成 `EvolutionProposal`，包含证据、预期收益、风险和回滚点 |
| 3 | QA/Safety Agent 审查提案是否基于足够记忆证据 |
| 4 | 系统生成 harness patch，优先修改配置、prompt、skill 模板，而不是核心代码 |
| 5 | 运行 `unit tests + replay tests + sandbox smoke tests` |
| 6 | 通过则提升 harness 版本，例如 `harness_version=0.3.1` |
| 7 | 未通过则保存失败提案，进入 Reflective Memory，不合入 |

建议设置进化触发阈值：

| 触发器 | 阈值示例 |
|---|---|
| 同类数据格式错误重复出现 | >= 3 次 |
| 某实验模板导致用户反复补交 | >= 2 次 |
| 某拟合算法在相似任务中持续优于默认算法 | >= 3 次且误差下降 >= 15% |
| RAG 检索噪声过高 | QA 评分连续低于 0.6 |
| 任务恢复失败或状态不一致 | 任意一次触发高优先级修复 |

## 10. 染料配比计算路线

初版可以不追求最复杂物理模型，先实现可解释、可迭代的混合模型。

| 阶段 | 方法 | 说明 |
|---|---|---|
| 初始实验设计 | 单染料浓度梯度 UV/Vis 数据 | 例如 0.1-0.9 mg/ml，梯度由智能体根据染料和历史经验决定 |
| 光谱预处理 | 插值到统一波长网格、平滑、归一化 | 默认 380-700 nm，可根据任务扩展 |
| 混合建模 | Beer-Lambert 线性吸收近似 + 约束优化 | 初版可落地，后续自进化可替换更复杂模型 |
| 目标函数 | CIE xy 距离 + 光谱误差 + 浓度约束惩罚 | 保证结果贴近目标且实验可行 |
| 候选生成 | 网格搜索粗筛 + scipy optimize 精调 | 输出若干组浓度与比例 |
| 置信评估 | 数据覆盖度、拟合残差、历史相似度 | 用于决定是否继续向用户要实验 |

## 11. 用户数据格式建议

系统应允许用户上传 CSV 或 JSON，但由 Experiment Planner Agent 明确推荐格式。

推荐 CSV：

| 字段 | 示例 | 说明 |
|---|---|---|
| `dye_id` | `A` | 染料编号 |
| `concentration_mg_ml` | `0.1` | 浓度 |
| `wavelength_nm` | `380` | 波长 |
| `absorbance` | `0.235` | 吸光度 |
| `polarization_angle_deg` | `0` | 偏振角，可选 |
| `replicate_id` | `1` | 重复实验编号，可选 |

推荐 JSON：

```json
{
  "task_id": "task_001",
  "unit": {
    "concentration": "mg/ml",
    "wavelength": "nm"
  },
  "measurements": [
    {
      "dye_id": "A",
      "concentration_mg_ml": 0.1,
      "polarization_angle_deg": 0,
      "spectrum": [
        {"wavelength_nm": 380, "absorbance": 0.235}
      ]
    }
  ]
}
```

## 12. 验收指标

| 类别 | 指标 | 目标 |
|---|---|---|
| 多智能体 | 至少 5 个职责明确的智能体参与主流程 | 每个智能体有输入输出 schema |
| 断点恢复 | 人工等待后可用 `task_id` 恢复 | 恢复成功率 100% 于测试样例 |
| 数据处理 | 能生成并执行沙箱脚本 | 脚本、输入、输出、日志均可追踪 |
| 记忆 | 每次运行生成结构化记忆 | 可被下一次相似任务检索到 |
| RAG | 支持补充知识和历史经验检索 | 检索结果带来源引用 |
| 自进化 | 能基于记忆提出并验证 harness 修改 | 至少完成 prompt/配置级自动进化 |
| 最终输出 | 输出一组或多组浓度与比例 | 包含误差、置信度和后续实验建议 |

## 13. 实施里程碑

| 阶段 | 时间建议 | 交付物 |
|---|---:|---|
| M1：基础框架 | 1 周 | 任务 schema、SQLite、工作区目录、状态机骨架 |
| M2：多智能体闭环 | 1 周 | 6 个智能体、任务理解、实验设计、用户等待 |
| M3：数据处理与配比优化 | 1-2 周 | 数据校验、沙箱脚本、CIE 计算、配比推荐 |
| M4：记忆与 RAG | 1 周 | 四类记忆、向量检索、相似任务召回 |
| M5：自进化模块 | 1-2 周 | 进化提案、patch 生成、测试验证、版本记录 |
| M6：端到端测试 | 1 周 | 示例任务、恢复测试、进化测试、最终报告 |

## 14. 风险与应对

| 风险 | 表现 | 应对 |
|---|---|---|
| 自进化失控 | 自动改代码导致系统不可复现 | 限制初期只改配置、prompt、模板；核心代码需测试通过 |
| 用户数据格式混乱 | CSV/JSON 缺字段、单位混用 | 数据 schema 明确化，校验失败自动生成补交说明 |
| 化学模型过简 | 线性混合无法逼近目标 CIE | 保留迭代实验机制，引入非线性项和历史经验修正 |
| 断点状态损坏 | 恢复后上下文丢失 | 每节点 checkpoint + artifact checksum + replay 日志 |
| RAG 召回噪声 | 历史经验误导新任务 | 引入相似度阈值、QA 评分、来源追踪 |
| 沙箱脚本风险 | 生成代码访问越界或破坏文件 | 限定工作目录、禁用危险调用、执行前静态扫描 |

## 15. 推荐结论

如果后续目标是尽快做出可运行、可验收、可写论文方法章节的系统，优先选择方案 A。它的创新点不会停留在“记忆检索”层面，而是通过 Memory Curator + Evolution Engineer + patch 验证闭环，把经验真正转化为 harness 的受控改进。同时，状态机天然适合处理“用户去做实验，几天后再回来补数据”的异步任务。
