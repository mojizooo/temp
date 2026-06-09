# 子方案 07：Memory、RAG 与 Memory Observatory

## 1. 目标

实现系统的长期经验积累与检索能力，并通过 Memory Observatory 对跨 case 表现进行统计分析，发现可驱动 harness 自进化的模式。

| 项 | 内容 |
|---|---|
| 输入 | 事件日志、黑板快照、artifact、脚本、最终结果 |
| 输出 | 结构化记忆、向量索引、相似案例、进化信号 |
| 成功标准 | 新 case 能检索历史经验；Observatory 能输出可操作的改进建议 |

## 2. 记忆类型

| 记忆类型 | 内容 | 用途 |
|---|---|---|
| Episodic Memory | 单次 case 的任务过程、决策、用户交互、结果 | 相似任务召回、任务复盘 |
| Semantic Memory | 染料、CIE、偏振光、实验设计知识摘要 | 领域推理增强 |
| Procedural Memory | 成功脚本、数据处理流程、优化配置 | 代码和流程复用 |
| Reflective Memory | 失败原因、审查意见、改进建议 | 自进化信号 |
| Evolution Memory | genome mutation、replay 结果、版本晋升历史 | 进化谱系追踪 |

## 3. 记忆写入时机

| 时机 | 写入内容 |
|---|---|
| case 创建后 | 任务签名、目标 CIE、染料集合 |
| 实验请求后 | 实验矩阵、数据 schema、用户待办 |
| 用户补交数据后 | 数据质量、缺失项、补交轮数 |
| 沙箱执行后 | 脚本、输入输出、成功/失败模式 |
| 配方推荐后 | 候选配方、误差、置信度 |
| case 结束后 | case 摘要、成功经验、失败反思 |
| genome 进化后 | mutation 证据、replay 分数、晋升结果 |

## 4. 记忆 Schema

```python
class MemoryRecord(BaseModel):
    memory_id: str
    memory_type: Literal[
        "episodic",
        "semantic",
        "procedural",
        "reflective",
        "evolution"
    ]
    case_id: str | None
    title: str
    summary: str
    content: dict
    tags: list[str]
    evidence_refs: list[str]
    quality_score: float
    created_at: datetime
```

## 5. RAG 检索策略

| 检索场景 | Query 构成 | 过滤条件 | 返回 |
|---|---|---|---|
| 新任务理解 | 目标 CIE + 染料集合 + 任务知识 | 相似染料、相似 CIE | 成功 case、失败提醒 |
| 实验设计 | 染料数 + 浓度范围 + 历史数据缺口 | experiment_plan | 实验矩阵模板 |
| 数据处理 | 文件列名 + 数据格式 + 测量类型 | procedural | 可复用脚本 |
| 配方优化 | 数据覆盖度 + 目标误差 | formula_candidate | 模型和参数经验 |
| 自进化 | 失败模式 + 指标趋势 | reflective/evolution | mutation 建议 |

## 6. Memory Observatory 指标

| 指标 | 计算方式 | 用途 |
|---|---|---|
| `case_success_rate` | 成功 case / 总 case | 衡量系统整体效果 |
| `avg_user_rounds` | 用户补交轮数均值 | 判断实验请求清晰度 |
| `schema_error_rate` | 数据格式错误次数 / 数据提交次数 | 触发 schema 模板进化 |
| `sandbox_failure_rate` | 脚本失败次数 / 沙箱运行次数 | 触发代码生成策略进化 |
| `formula_error_distribution` | 候选 CIE 误差分布 | 判断优化策略表现 |
| `critic_blocking_rate` | blocking critique 次数 / 决议次数 | 判断委员会流程质量 |
| `rag_hit_quality` | RAG 证据被采纳比例 | 调整检索权重 |
| `genome_version_score` | 按版本聚合任务表现 | 选择晋升或回滚 |

## 7. 进化信号生成

| 模式 | 触发条件 | 进化建议 |
|---|---|---|
| 用户频繁补交 | `avg_user_rounds > 1.5` | 改进实验请求 prompt 和 schema |
| CSV 缺列高发 | 某列缺失率 > 30% | 用户模板中突出该列 |
| 某脚本反复失败 | 相同错误 >= 3 次 | 修改 Data Engineering prompt 或脚本模板 |
| 优化器表现差 | CIE 误差连续高 | 调整 optimizer 优先级 |
| Critic 经常 veto | blocking rate 高 | 提前召集相关专家 |
| RAG 误召回 | evidence 采纳率低 | 调低某类 memory 权重 |

## 8. 实现步骤

| 步骤 | 工程动作 | 验收 |
|---|---|---|
| 1 | 实现 memory schema 与本地存储 | 可写入和读取 memory |
| 2 | 实现 embedding 与向量索引 | query 返回相似 memory |
| 3 | 实现 case summarizer | 从事件生成结构化摘要 |
| 4 | 实现 procedural memory 写入 | 成功脚本可被检索 |
| 5 | 实现 Observatory 指标计算 | 输出 dashboard JSON |
| 6 | 实现进化信号生成 | 输出 `EvolutionSignal` 列表 |

## 9. 测试验收

| 测试 | 验收标准 |
|---|---|
| memory write/read | 写入后可按 id 读取 |
| semantic search | 相似染料任务召回历史 case |
| procedural retrieval | 相似 CSV 格式召回处理脚本 |
| observatory metrics | 用 mock events 计算准确指标 |
| evolution signal | 重复 schema 错误触发改进建议 |

