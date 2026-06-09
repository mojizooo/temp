# 子方案 01：Case Blackboard 与 Event Store

## 1. 目标

实现方案 B 的状态核心：每个任务都有一个共享黑板快照，同时所有状态变化以事件日志形式不可变追加。黑板用于快速读取当前状态，事件日志用于审计、恢复、记忆分析和自进化 replay。

| 项 | 内容 |
|---|---|
| 输入 | 用户任务、智能体提案、工具执行结果、用户反馈 |
| 输出 | `blackboard.json`、`events.jsonl`、事件索引 |
| 成功标准 | 任意 case 可由事件日志完整 replay 出最新黑板 |

## 2. 设计边界

| 包含 | 不包含 |
|---|---|
| 事件模型、事件追加、黑板更新、快照保存、replay | 智能体具体推理、配方优化算法 |
| 事件合法性校验、幂等追加、checksum | 长期 memory 语义压缩 |
| case 状态机基础状态 | UI 展示 |

## 3. Blackboard 数据结构

| 区域 | 内容 | 示例 |
|---|---|---|
| `case` | 任务基础信息 | 目标 CIE、染料列表、用户知识 |
| `phase` | 当前阶段 | `planning`, `awaiting_user_data`, `analyzing`, `finalized` |
| `slots` | 结构化槽位 | 数据缺口、实验矩阵、目标函数配置 |
| `proposals` | 智能体提案列表 | 实验计划、拟合计划、配方候选 |
| `critiques` | 审查意见 | 缺少偏振角、浓度单位不一致 |
| `decisions` | 阶段决议 | 采纳哪个实验计划 |
| `artifacts` | 文件引用 | 用户 CSV、生成脚本、输出报告 |
| `metrics` | 任务指标 | 用户补交轮数、拟合误差、置信度 |

## 4. Event 类型

| Event | 触发时机 | Payload 要点 |
|---|---|---|
| `CASE_CREATED` | 新任务创建 | `target_cie`, `dyes`, `knowledge_refs` |
| `BLACKBOARD_SLOT_UPDATED` | 更新黑板槽位 | `slot_path`, `old_hash`, `new_value` |
| `AGENT_PROPOSAL_ADDED` | 智能体提交提案 | `agent_id`, `proposal_type`, `content` |
| `CRITIQUE_ADDED` | 审查者提交意见 | `target_ref`, `issues`, `severity` |
| `COUNCIL_DECISION_MADE` | 委员会形成决议 | `selected_refs`, `rationale`, `next_action` |
| `USER_DATA_REQUESTED` | 向用户请求实验数据 | `schema`, `instructions`, `missing_items` |
| `CASE_SUSPENDED` | 任务进入等待 | `reason`, `resume_token`, `snapshot_hash` |
| `USER_DATA_RECEIVED` | 用户补交数据 | `artifact_ids`, `checksum`, `format` |
| `ARTIFACT_REGISTERED` | 新文件产物登记 | `path`, `kind`, `checksum` |
| `SANDBOX_RUN_COMPLETED` | 沙箱脚本完成 | `script_ref`, `output_refs`, `status` |
| `FORMULA_RECOMMENDED` | 生成候选配方 | `candidates`, `error_metrics` |
| `MEMORY_WRITTEN` | 写入长期记忆 | `memory_ids`, `tags` |
| `GENOME_MUTATION_PROPOSED` | 生成进化候选 | `mutation_id`, `diff`, `evidence_refs` |
| `GENOME_PROMOTED` | 新 genome 晋升 | `old_version`, `new_version`, `score` |

## 5. 核心接口

```python
class EventStore:
    def append(self, event: Event) -> EventReceipt: ...
    def list_events(self, case_id: str) -> list[Event]: ...
    def replay(self, case_id: str) -> CaseBlackboard: ...
    def verify_chain(self, case_id: str) -> VerificationReport: ...

class BlackboardStore:
    def load(self, case_id: str) -> CaseBlackboard: ...
    def save_snapshot(self, board: CaseBlackboard) -> SnapshotReceipt: ...
    def apply_event(self, board: CaseBlackboard, event: Event) -> CaseBlackboard: ...
```

## 6. 事件链完整性

每条事件建议包含 `prev_event_hash` 与 `event_hash`，形成轻量链式校验。

| 字段 | 用途 |
|---|---|
| `event_hash` | 防止事件内容被静默篡改 |
| `prev_event_hash` | 校验事件顺序 |
| `payload_hash` | 大 payload 或 artifact 的稳定引用 |
| `schema_version` | 支持未来事件模型演化 |

## 7. Replay 规则

| 步骤 | 规则 |
|---|---|
| 1 | 从空黑板开始 |
| 2 | 读取 `events.jsonl` 并按 `timestamp + sequence` 排序 |
| 3 | 对每条事件做 schema 校验 |
| 4 | 调用对应 reducer 更新黑板 |
| 5 | 完成后计算 snapshot hash |
| 6 | 与 `blackboard.json` 中记录的 hash 对比 |

## 8. 实现步骤

| 步骤 | 工程动作 | 验收 |
|---|---|---|
| 1 | 定义 `Event`, `EventType`, `EventReceipt` schema | 非法 payload 被拒绝 |
| 2 | 实现 JSONL append-only 写入 | 并发写入不破坏文件 |
| 3 | 实现事件 reducer | 关键事件能更新黑板 |
| 4 | 实现 snapshot 保存与读取 | 快照 hash 可验证 |
| 5 | 实现 replay | 从事件重建黑板 |
| 6 | 实现 chain verify | 人为修改事件后能发现 |

## 9. 测试验收

| 测试 | 验收标准 |
|---|---|
| 创建 case replay | replay 后 phase 与 slots 正确 |
| 事件顺序测试 | 乱序事件可被排序或拒绝 |
| 快照损坏恢复 | 删除 `blackboard.json` 后可由事件恢复 |
| 事件篡改检测 | 修改 payload 后 verify 失败 |
| artifact 引用测试 | 事件引用不存在 artifact 时失败 |

