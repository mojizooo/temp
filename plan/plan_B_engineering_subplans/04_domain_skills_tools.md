# 子方案 04：领域 Skills 与 Tools

## 1. 目标

为偏振光合成与染料配比任务构建可复用的领域技能和工具接口，让智能体不仅能“讨论”，还能调用确定性能力完成实验设计、数据校验、光谱计算和 CIE 目标评估。

| 项 | 内容 |
|---|---|
| 输入 | 染料列表、目标 CIE、用户补充知识、实验数据 |
| 输出 | 实验矩阵、数据 schema、光谱计算结果、配比候选 |
| 成功标准 | 核心化学任务不依赖纯自然语言推断，关键计算由工具完成 |

## 2. Skills 与 Tools 的边界

| 类型 | 定义 | 示例 |
|---|---|---|
| Skill | 面向智能体的高层领域能力模板 | 如何设计最小浓度梯度实验 |
| Tool | 可执行、可测试、确定性的函数或服务 | 读取 CSV、计算 CIE、运行优化器 |

## 3. Skills 清单

| Skill | 触发阶段 | 输入 | 输出 |
|---|---|---|---|
| `chemical_constraint_mapping` | intake | 染料、目标、补充知识 | 化学约束、风险、假设 |
| `minimal_experiment_matrix` | experiment design | 染料数、浓度范围、历史经验 | 实验矩阵 |
| `data_schema_design` | experiment design | 实验矩阵、测量条件 | CSV/JSON schema |
| `uv_vis_processing_plan` | data validation | 上传数据摘要 | 清洗、插值、异常值处理计划 |
| `cie_target_reasoning` | modeling | 目标 CIE、光谱数据 | 目标函数建议 |
| `polarization_condition_handling` | modeling | 偏振角、偏振态数据 | 偏振修正策略 |
| `mixture_formula_search_plan` | formula search | 预处理数据、约束 | 优化路线 |
| `case_reflection` | final/reflection | 全部事件摘要 | 经验记忆与进化信号 |

## 4. Tools 清单

| Tool | 输入 | 输出 | 约束 |
|---|---|---|---|
| `artifact_tool` | 文件路径、kind | artifact id、checksum | 路径必须在 case 工作区 |
| `csv_json_validator` | 数据文件、schema | 校验报告 | 不修改原始文件 |
| `spectrum_processor` | 原始光谱表 | 标准波长网格数据 | 保留处理参数 |
| `cie_calculator` | 光谱、照明体、观察者 | CIE XYZ/xy | 参数必须显式记录 |
| `experiment_matrix_builder` | 染料、浓度范围、波长范围 | 实验矩阵 | 可被 genome 配置影响 |
| `polarization_normalizer` | 多偏振角数据 | 标准化偏振数据 | 不足时输出缺口 |
| `mixture_optimizer` | 光谱矩阵、目标 CIE、约束 | 候选配方 | 输出误差和置信度 |
| `rag_retriever` | query、filters | evidence list | 返回来源和相似度 |
| `sandbox_runner` | script、inputs | 执行报告 | 受限目录执行 |

## 5. 工具调用契约

所有工具返回统一结果：

```python
class ToolResult(BaseModel):
    tool_name: str
    status: Literal["ok", "error", "partial"]
    output: dict
    artifacts: list[str] = []
    warnings: list[str] = []
    error: str | None = None
    metrics: dict = {}
```

工具调用必须写入事件：

| 事件 | 内容 |
|---|---|
| `TOOL_CALL_STARTED` | 工具名、输入 hash、调用智能体 |
| `TOOL_CALL_COMPLETED` | 状态、输出摘要、artifact 引用 |
| `TOOL_CALL_FAILED` | 错误类型、可重试建议 |

## 6. 实验矩阵生成规则

| 参数 | 默认值 | 说明 |
|---|---:|---|
| 波长范围 | 380-700 nm | 可由用户任务或 genome 覆盖 |
| 波长步长 | 1 或 5 nm | 取决于用户实验能力 |
| 浓度范围 | 0.1-0.9 mg/ml | 初始默认，后续自进化 |
| 浓度梯度 | 0.1 mg/ml | 可按染料数量和历史经验调整 |
| 偏振角 | 0/45/90 deg 可选 | 视偏振光任务要求 |
| 重复实验 | 1-3 次可选 | 用于估计噪声 |

## 7. 实现步骤

| 步骤 | 工程动作 | 验收 |
|---|---|---|
| 1 | 定义 skill registry | 能按名字加载 skill 描述 |
| 2 | 定义 tool registry | Agent 只能调用注册工具 |
| 3 | 实现 artifact、validator、matrix builder | 可完成实验设计闭环 |
| 4 | 实现 spectrum 与 CIE 工具 | 给定样例光谱能输出 CIE |
| 5 | 实现 optimizer 工具壳 | 初期可用简化线性模型 |
| 6 | 将工具调用写入事件 | 可审计和 replay |

## 8. 测试验收

| 测试 | 验收标准 |
|---|---|
| matrix builder | 染料 A/B/C 生成完整浓度矩阵 |
| validator | 缺列、单位错误、波长不足能识别 |
| CIE calculator | 标准样例输出稳定 |
| tool registry | 未注册工具不可调用 |
| event audit | 工具输入输出摘要进入事件日志 |

