# 子方案 03：多智能体委员会编排

## 1. 目标

实现方案 B 的多智能体协作核心。系统通过 Chair Agent 组织多个专家智能体围绕同一个 case 黑板进行提案、反驳、投票和结论合并，形成可执行实验请求或最终染料配方。

| 项 | 内容 |
|---|---|
| 输入 | CaseBlackboard、RAG 上下文、历史记忆、工具结果 |
| 输出 | AgentProposal、Critique、CouncilDecision |
| 成功标准 | 每个阶段都能形成结构化、可审计、可 replay 的委员会决议 |

## 2. 智能体角色与职责

| 智能体 | 必须能力 | 主要阶段 | 输出 schema |
|---|---|---|---|
| Chair Agent | 议程控制、合并结论、阶段路由 | 全阶段 | `CouncilDecision` |
| Chemical PI Agent | 化学约束、染料知识、实验风险 | 任务理解、实验设计、结果审查 | `AgentProposal` |
| Spectral Modeling Agent | 光谱处理、CIE 计算、混合模型 | 数据分析、配方优化 | `AgentProposal` |
| Experiment Strategist Agent | 最小实验矩阵、数据需求设计 | 实验设计、迭代补数 | `AgentProposal` |
| Data Engineering Agent | 数据 schema、清洗脚本、沙箱计划 | 数据接收、数据处理 | `AgentProposal` |
| Critic Agent | 反方审查、漏洞识别、置信校准 | 每个关键决议前 | `Critique` |
| Memory & Evolution Agent | 经验检索、反思、进化信号提取 | 任务开始、任务结束、失败后 | `AgentProposal` |

## 3. 委员会会议类型

| 会议 | 触发条件 | 参与智能体 | 目标 |
|---|---|---|---|
| `intake_meeting` | 新 case 创建 | Chair、Chemical PI、Memory & Evolution | 标准化任务、检索相似案例 |
| `experiment_design_meeting` | 数据不足 | Chair、Chemical PI、Experiment Strategist、Critic | 形成用户实验请求 |
| `data_validation_meeting` | 用户补交数据 | Chair、Data Engineering、Critic | 判断数据能否进入分析 |
| `modeling_meeting` | 数据校验通过 | Chair、Spectral Modeling、Data Engineering、Critic | 选择拟合路线和脚本 |
| `formula_review_meeting` | 产生候选配方 | 全体按需 | 审查候选配方是否可交付 |
| `reflection_meeting` | 阶段结束或任务结束 | Chair、Memory & Evolution、Critic | 写入记忆和进化信号 |

## 4. 编排状态

| 状态 | 说明 | 下一步 |
|---|---|---|
| `case_created` | 初始任务已创建 | `intake_meeting` |
| `needs_experiment_plan` | 需要设计实验 | `experiment_design_meeting` |
| `awaiting_user_data` | 等待用户补交数据 | 人类反馈恢复 |
| `data_received` | 已收到用户数据 | `data_validation_meeting` |
| `ready_for_modeling` | 数据可分析 | `modeling_meeting` |
| `formula_candidates_ready` | 候选配方已生成 | `formula_review_meeting` |
| `needs_more_data` | 结果不达标 | 回到实验设计 |
| `finalized` | 输出最终结果 | `reflection_meeting` |

## 5. 核心输出 Schema

```python
class AgentProposal(BaseModel):
    proposal_id: str
    case_id: str
    agent_id: str
    proposal_type: Literal[
        "experiment_plan",
        "data_schema",
        "modeling_plan",
        "formula_candidate",
        "memory_reflection",
        "genome_mutation"
    ]
    content: dict
    evidence_refs: list[str] = []
    assumptions: list[str] = []
    risks: list[str] = []
    confidence: float

class Critique(BaseModel):
    critique_id: str
    target_ref: str
    issues: list[dict]
    blocking: bool
    recommendation: Literal["accept", "revise", "reject"]

class CouncilDecision(BaseModel):
    decision_id: str
    phase: str
    selected_proposal_ids: list[str]
    rationale: str
    next_action: str
    user_visible_message: str | None = None
```

## 6. 决策策略

| 策略 | 使用场景 | 规则 |
|---|---|---|
| Chair 合并 | 普通阶段 | Chair 汇总提案与 critique，形成单一决议 |
| 加权投票 | 多个候选配方或实验计划 | 按证据强度、风险、历史成功率、成本评分 |
| Critic veto | 安全或数据完整性问题 | 存在 blocking issue 时不能进入下一阶段 |
| 历史偏置 | 有相似成功案例 | Memory & Evolution Agent 提供加权建议 |

评分建议：

| 因子 | 权重建议 | 说明 |
|---|---:|---|
| 证据充分性 | 0.30 | 是否有数据、RAG、历史 case 支撑 |
| 实验成本 | 0.15 | 需要用户补做实验的复杂度 |
| 风险 | 0.20 | 化学可行性、数据歧义、模型不确定性 |
| 历史成功率 | 0.20 | 相似任务中策略表现 |
| 可复现性 | 0.15 | 是否有明确 schema、脚本和参数 |

## 7. LLM 调用策略

| 场景 | 建议 |
|---|---|
| 结构化输出 | 使用 JSON schema 或 Pydantic parser |
| 长上下文 | 只给智能体当前阶段必要黑板摘要 |
| RAG 证据 | 证据引用只传摘要和 artifact id，不传全部历史 |
| 成本控制 | Critic 和 Chair 可调用较强模型，普通专家可用较低成本模型 |
| 可复现 | 保存 prompt、model、temperature、输入摘要和输出 |

## 8. 实现步骤

| 步骤 | 工程动作 | 验收 |
|---|---|---|
| 1 | 实现 `BaseAgent` 与结构化输出解析 | 错误 JSON 可重试 |
| 2 | 实现 7 个 Agent wrapper | 每个能接收黑板摘要并输出 schema |
| 3 | 实现 `CouncilOrchestrator` | 能按 phase 召集会议 |
| 4 | 实现 proposal/critique/decision 事件写入 | 所有会议产物进事件日志 |
| 5 | 实现投票与 veto 策略 | blocking critique 能阻断推进 |
| 6 | 实现会议摘要写入黑板 | 黑板只保留关键摘要，长文本进 artifact |

## 9. 测试验收

| 测试 | 验收标准 |
|---|---|
| intake meeting | 新 case 可形成任务摘要和下一步 |
| experiment design meeting | 能输出用户可执行实验请求 |
| critic veto | 缺少单位时不能进入建模 |
| voting | 多候选 proposal 能选出一个 |
| event logging | 每次会议都有 proposal、critique、decision 事件 |

