# 子方案 10：实施路线图、分工与风险控制

## 1. 目标

给出方案 B 的工程落地顺序、模块依赖、人员分工建议和阶段性交付标准。该路线图以“先闭环，再智能，再进化”为原则，避免一开始就陷入过重的多智能体复杂度。

## 2. 里程碑

| 里程碑 | 周期建议 | 核心目标 | 交付物 |
|---|---:|---|---|
| M0 | 2-3 天 | 工程骨架与 schema | 目录、配置、核心 Pydantic schema、最小 CLI |
| M1 | 1 周 | 黑板事件与恢复 | CaseBlackboard、EventStore、snapshot/replay |
| M2 | 1 周 | 人类反馈闭环 | 实验请求、挂起、resume、CSV/JSON 校验 |
| M3 | 1 周 | 最小委员会 | Chair、Experiment、Critic、Data、Memory 五角色 |
| M4 | 1-2 周 | 数据沙箱与光谱处理 | 脚本生成、沙箱执行、标准数据表 |
| M5 | 1-2 周 | 配比优化 | CIE 计算、线性混合、候选配方 |
| M6 | 1 周 | Memory/RAG | case memory、procedural memory、相似召回 |
| M7 | 1-2 周 | Harness Genome | genome 配置、mutation、replay、晋升 |
| M8 | 1 周 | 验收和论文展示材料 | golden cases、进化前后对比报告 |

## 3. 模块依赖

| 模块 | 依赖 | 被依赖 |
|---|---|---|
| Project Scaffold | 无 | 全部模块 |
| Blackboard/EventStore | Scaffold | Resume、Council、Memory、Evolution |
| Human Loop Resume | Blackboard/EventStore | Data Pipeline、E2E |
| Agent Council | Blackboard/EventStore、Genome | 实验设计、审查、最终报告 |
| Domain Tools | Scaffold | Data Pipeline、Formula Engine |
| Sandbox Pipeline | Human Loop、Domain Tools | Formula Engine、Procedural Memory |
| Formula Engine | Domain Tools、Sandbox Pipeline | Final Report、Evaluation |
| Memory/RAG | EventStore、Artifacts | Council、Evolution |
| Harness Genome | Scaffold、Memory | Council、Evolution Lab |
| Evaluation | 全部核心模块 | 发布验收 |

## 4. 推荐团队分工

| 角色 | 负责模块 |
|---|---|
| 架构负责人 | schema、模块边界、事件模型、genome 设计 |
| 后端工程师 | CLI/API、Blackboard、EventStore、Resume |
| 智能体工程师 | Agent Council、prompt、结构化输出、会议策略 |
| 数据/算法工程师 | 光谱处理、CIE 计算、配方优化、评估数据 |
| 平台/安全工程师 | 沙箱执行、artifact 管理、路径安全 |
| RAG/记忆工程师 | Memory、向量索引、Observatory |
| 测试工程师 | golden cases、集成测试、replay 测试、验收报告 |

## 5. MVP 范围

建议首个 MVP 不实现完整开放式自进化，而是确保一条可演示闭环：

| 包含 | 暂缓 |
|---|---|
| 5 个智能体：Chair、Experiment、Data、Critic、Memory | 7 个智能体全量复杂辩论 |
| CSV 数据格式 | 任意复杂用户格式自动适配 |
| 线性混合 + 网格搜索 + 最小二乘 | 复杂非线性物理模型 |
| 事件 replay 恢复 | 分布式并发 case |
| prompt/config 级 genome mutation | 自动修改核心代码 |
| 3-5 个 golden cases | 大规模真实实验集 |

## 6. 风险控制

| 风险 | 等级 | 控制措施 |
|---|---|---|
| 多智能体输出不稳定 | 高 | 强制 schema、低温度、失败重试、Chair 合并 |
| 自进化过度复杂 | 高 | 初期只进化 prompt/config，并必须 replay |
| 数据格式混乱 | 中 | 强制推荐 CSV schema，错误时输出补交报告 |
| 光谱模型准确性不足 | 中 | 明确置信度，支持请求下一轮实验 |
| 沙箱安全 | 高 | 路径限制、import 白名单、超时、禁止网络 |
| 事件日志膨胀 | 中 | 快照压缩、长期记忆只保存摘要 |
| 工程周期失控 | 高 | 按 MVP 锁范围，先端到端再扩展 |

## 7. 每周交付建议

| 周 | 交付目标 | 验收演示 |
|---:|---|---|
| 1 | case 创建、事件写入、黑板 replay | 删除快照后恢复 case |
| 2 | 挂起恢复和用户数据校验 | 上传缺字段 CSV 得到补交说明 |
| 3 | 最小委员会实验请求 | 多智能体形成实验矩阵 |
| 4 | 沙箱标准化数据 | 用户 CSV 转标准表并保存日志 |
| 5 | 配方优化初版 | synthetic 数据输出候选比例 |
| 6 | 记忆与 RAG | 新 case 召回相似历史 case |
| 7 | genome mutation | schema 错误模式触发 prompt 改进 |
| 8 | 端到端验收 | 展示完整 case 和进化前后对比 |

## 8. 论文/汇报亮点映射

| 系统能力 | 可展示证据 |
|---|---|
| 多智能体编排 | proposal、critique、vote、decision 事件链 |
| 自进化 | genome mutation、replay score、版本晋升记录 |
| 稳健断点恢复 | `CASE_SUSPENDED` 到 `USER_DATA_RECEIVED` 的恢复演示 |
| 代码作为记忆 | 沙箱脚本 artifact 与 procedural memory |
| RAG + 经验复用 | 相似 case 检索影响实验计划 |
| 化学任务落地 | 目标 CIE 到染料浓度/比例候选 |

## 9. 最终交付清单

| 交付物 | 内容 |
|---|---|
| 工程代码 | `src/` 下完整模块 |
| 配置 | `configs/app.yaml`, `configs/genome.yaml` |
| 示例数据 | `examples/golden_cases/` |
| 测试 | 单测、集成、replay、沙箱安全测试 |
| 文档 | 使用说明、模块说明、实验报告 |
| 演示 | 创建 case、挂起恢复、配方输出、自进化晋升 |
| 评估报告 | 进化前后指标对比 |

