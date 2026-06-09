# 子方案 08：Harness Genome 与 Evolution Lab

## 1. 目标

将方案 B 的自进化能力工程化：把智能体角色、prompt、工具策略、记忆权重、委员会规则等抽象为可版本化的 Harness Genome；通过 Evolution Lab 生成 mutation，并使用历史 case replay 验证后晋升。

| 项 | 内容 |
|---|---|
| 输入 | Memory Observatory 指标、Reflective Memory、历史 case |
| 输出 | GenomeMutation、replay 报告、新 genome 版本 |
| 成功标准 | 至少能完成一次配置/prompt 级 mutation，并通过 replay 晋升 |

## 2. Genome 结构

```yaml
version: 0.1.0
agents:
  chair:
    enabled: true
    prompt_template: prompts/chair_v1.md
    model_profile: strong_reasoning
  critic:
    enabled: true
    veto_enabled: true
council:
  max_rounds: 2
  voting_policy: weighted_vote
  blocking_critique_required: true
tools:
  mixture_optimizer:
    algorithm_priority: [grid_search, least_squares]
    top_k: 5
skills:
  experiment_matrix:
    default_wavelength_range_nm: [380, 700]
    default_concentration_range_mg_ml: [0.1, 0.9]
    default_step_mg_ml: 0.1
memory:
  retrieval_top_k: 8
  episodic_weight: 0.4
  procedural_weight: 0.3
  reflective_weight: 0.3
evolution:
  min_cases_for_mutation: 3
  replay_required: true
  auto_promote_threshold: 0.82
```

## 3. 可进化范围

| 区域 | 初期允许自动进化 | 后期可进化 | 风险 |
|---|---|---|---|
| Prompt | 是 | 是 | 中 |
| 工具参数 | 是 | 是 | 中 |
| RAG 权重 | 是 | 是 | 低 |
| 委员会轮数 | 是 | 是 | 低 |
| 智能体启停 | 受限 | 是 | 中 |
| 核心代码 | 否 | 需人工或强测试 | 高 |
| 沙箱安全策略 | 否 | 需人工 | 高 |

## 4. Mutation Schema

```python
class GenomeMutation(BaseModel):
    mutation_id: str
    base_version: str
    target_area: Literal["prompt", "tools", "skills", "memory", "council", "agents"]
    diff: dict
    evidence_refs: list[str]
    expected_benefit: str
    risk_level: Literal["low", "medium", "high"]
    replay_case_ids: list[str]
```

## 5. Evolution Lab 流程

| 步骤 | 说明 |
|---|---|
| 1 | 从 Observatory 获取 `EvolutionSignal` |
| 2 | Memory & Evolution Agent 生成 mutation 候选 |
| 3 | QA/Critic 检查证据是否足够、风险是否可控 |
| 4 | 生成候选 genome 目录 `genomes/{version_candidate}/` |
| 5 | 对 golden cases 和相关历史 cases 执行 replay |
| 6 | 计算进化评分 |
| 7 | 达到阈值则晋升，写入 `GENOME_PROMOTED` |
| 8 | 未通过则写入 evolution memory，不合入 |

## 6. Replay 评估指标

| 指标 | 方向 | 说明 |
|---|---|---|
| `task_success_score` | 越高越好 | 是否达到目标 CIE 或形成合理下一步 |
| `user_round_reduction` | 越高越好 | 用户补交轮数是否降低 |
| `schema_error_reduction` | 越高越好 | 数据格式错误是否降低 |
| `formula_error_improvement` | 越高越好 | CIE 误差是否下降 |
| `sandbox_success_rate` | 越高越好 | 生成脚本成功率 |
| `critic_issue_reduction` | 越高越好 | blocking issue 是否减少 |
| `cost_delta` | 越低越好 | LLM 调用次数和 token 成本变化 |

综合评分示例：

```text
evolution_score =
  0.25 * task_success_score
+ 0.15 * user_round_reduction
+ 0.15 * schema_error_reduction
+ 0.20 * formula_error_improvement
+ 0.10 * sandbox_success_rate
+ 0.10 * critic_issue_reduction
- 0.05 * cost_delta
```

## 7. 版本晋升规则

| 规则 | 要求 |
|---|---|
| 证据数量 | 至少来自 3 个 case 或 1 个高严重失败 |
| replay | 必须通过 golden cases |
| 分数 | 综合评分高于当前 genome 且超过阈值 |
| 风险 | 高风险 mutation 不自动晋升 |
| 回滚 | 晋升前保留当前版本指针 |
| 审计 | mutation、replay、晋升都写入事件和 evolution memory |

## 8. 实现步骤

| 步骤 | 工程动作 | 验收 |
|---|---|---|
| 1 | 定义 genome YAML schema | 非法配置启动失败 |
| 2 | 实现 genome loader 和版本目录 | 可切换版本运行 |
| 3 | 实现 mutation 生成与 diff | 能生成候选 genome |
| 4 | 实现 replay runner | 历史 case 可在候选 genome 下重放 |
| 5 | 实现评分器 | 输出对比报告 |
| 6 | 实现版本晋升和回滚 | 当前版本指针可变更 |

## 9. 测试验收

| 测试 | 验收标准 |
|---|---|
| genome validation | 缺少关键字段时报错 |
| mutation apply | diff 能生成新候选版本 |
| replay golden case | 候选版本能重放样例 |
| promotion | 分数达标时晋升 |
| rollback | 晋升后可回滚旧版本 |

