# 方案 B 工程子方案集合：多智能体委员会与元进化 Harness

## 1. 文档目标

本目录将 `plan_B_autogen_meta_evolution.md` 展开为可供工程专家逐步实现的子方案集合。每个子方案都对应一个相对独立的工程模块，包含目标、边界、核心对象、接口、实现步骤、测试验收和依赖关系。

| 子方案 | 文件 | 核心交付 | 建议顺序 |
|---|---|---|---:|
| 项目骨架与工程约定 | `00_project_scaffold_and_contracts.md` | 目录结构、配置约定、统一 schema、工程边界 | 1 |
| 黑板与事件溯源 | `01_blackboard_event_store.md` | CaseBlackboard、EventStore、snapshot/replay | 2 |
| 人类反馈与断点恢复 | `02_human_loop_resume.md` | 用户数据请求、挂起、恢复、补交校验 | 3 |
| 多智能体委员会编排 | `03_agent_council_orchestration.md` | Chair、专家智能体、提案、审查、投票、合并 | 4 |
| 领域 Skills 与 Tools | `04_domain_skills_tools.md` | 化学/光谱/CIE/实验设计技能与工具接口 | 5 |
| 数据沙箱与代码记忆 | `05_sandbox_data_pipeline.md` | 数据解析、脚本生成、沙箱执行、脚本 artifact | 6 |
| 染料配比优化引擎 | `06_formula_optimization_engine.md` | 光谱预处理、混合建模、候选配方搜索 | 7 |
| Memory、RAG 与 Observatory | `07_memory_rag_observatory.md` | 长短期记忆、向量检索、跨 case 模式分析 | 8 |
| Harness Genome 与 Evolution Lab | `08_harness_genome_evolution_lab.md` | genome 配置、mutation、replay eval、版本晋升 | 9 |
| 评估、测试与验收 | `09_evaluation_testing_acceptance.md` | 单测、集成、golden cases、验收指标 | 10 |
| 实施路线图与分工 | `10_delivery_roadmap.md` | 里程碑、团队分工、风险控制、最小闭环 | 11 |

## 2. 推荐总体实现策略

| 阶段 | 核心目标 | 产物 |
|---|---|---|
| Phase 0 | 先把工程边界定住 | schema、目录、配置、最小 CLI |
| Phase 1 | 实现可恢复的 case 生命周期 | 黑板、事件、挂起、恢复 |
| Phase 2 | 实现可观察的多智能体委员会 | 提案、审查、投票、合并 |
| Phase 3 | 跑通化学任务闭环 | 数据请求、沙箱处理、配方推荐 |
| Phase 4 | 积累和检索经验 | memory、RAG、脚本记忆 |
| Phase 5 | 做出自进化亮点 | genome mutation、历史 replay、版本晋升 |
| Phase 6 | 做工程验收与论文展示 | golden cases、进化前后对比报告 |

## 3. 系统主链路

```text
用户创建 case
  -> CaseBlackboard 初始化
  -> Agent Council 讨论
  -> 生成实验数据请求
  -> case 挂起
  -> 用户补交实验数据
  -> 断点恢复
  -> 沙箱脚本解析与处理数据
  -> 配比优化引擎生成候选方案
  -> 委员会审查与合并最终结果
  -> 写入 Memory/RAG
  -> Memory Observatory 发现模式
  -> Evolution Lab 生成并验证 genome mutation
  -> 通过后晋升新 harness version
```

## 4. 核心设计原则

| 原则 | 具体要求 |
|---|---|
| 事件优先 | 所有关键状态变化必须追加事件，不能只改内存对象 |
| 快照可重建 | `blackboard.json` 只是快照，必须能由 `events.jsonl` replay 重建 |
| Artifact 可追踪 | 用户数据、生成脚本、输出结果都必须有路径、checksum、来源事件 |
| 智能体输出结构化 | 所有提案、审查、投票、结论都用 Pydantic schema 约束 |
| 自进化先配置后代码 | 初期优先演化 genome 配置、prompt、策略，不直接改核心代码 |
| 安全沙箱 | 智能体生成代码只能访问当前 case 工作区 |
| 可评估 | 每个模块必须有单测或 golden case 验收指标 |

