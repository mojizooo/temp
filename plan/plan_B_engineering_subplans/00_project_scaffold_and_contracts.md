# 子方案 00：项目骨架与工程契约

## 1. 目标

建立方案 B 的统一工程骨架、配置入口、核心数据契约和模块边界。该子方案不实现复杂智能体逻辑，而是保证后续所有模块都能围绕同一组 schema、目录和接口推进。

| 项 | 内容 |
|---|---|
| 输入 | `requirement.md`、方案 B 总体设计 |
| 输出 | 项目目录、基础配置、核心 schema、最小 CLI/API 壳 |
| 成功标准 | 能创建 case、写入初始事件、生成工作区目录 |

## 2. 推荐技术栈

| 组件 | 推荐选择 | 说明 |
|---|---|---|
| 语言 | Python 3.11+ | 科学计算和智能体生态较成熟 |
| 数据模型 | Pydantic v2 | 约束智能体结构化输出 |
| 配置 | YAML + Pydantic Settings | genome、工具参数、路径配置统一管理 |
| 本地数据库 | SQLite | 保存 case 索引、事件索引、记忆元数据 |
| 文件存储 | 本地文件系统 | 保存 artifact、用户数据、脚本、报告 |
| 向量库 | Chroma 或 FAISS | 初期本地部署即可 |
| 科学计算 | numpy、pandas、scipy、colour-science | 光谱和 CIE 计算 |
| 测试 | pytest | 单测、集成、replay 测试 |

## 3. 目录结构

```text
ReAcT/
  src/
    app/
      cli.py
      api.py
      settings.py
    schemas/
      case.py
      event.py
      artifact.py
      council.py
      memory.py
      genome.py
      formula.py
    blackboard/
      store.py
      snapshot.py
      replay.py
    council/
      orchestrator.py
      chair.py
      policies.py
    agents/
      base.py
      chemical_pi.py
      spectral_modeling.py
      experiment_strategist.py
      data_engineering.py
      critic.py
      memory_evolution.py
      prompts/
    skills/
    tools/
    sandbox/
    formula/
    memory/
    rag/
    genome/
    evolution/
    eval/
  configs/
    app.yaml
    genome.yaml
    tool_policy.yaml
  cases/
  memories/
  genomes/
  tests/
  examples/
```

## 4. 核心实体契约

| 实体 | 作用 | 必备字段 |
|---|---|---|
| `Case` | 一个用户染料配比任务 | `case_id`, `target_cie`, `dyes`, `status`, `created_at` |
| `CaseBlackboard` | 当前 case 的共享状态快照 | `case`, `phase`, `slots`, `proposals`, `artifacts`, `decisions` |
| `Event` | 不可变状态变化记录 | `event_id`, `case_id`, `type`, `payload`, `timestamp`, `actor` |
| `Artifact` | 文件型产物 | `artifact_id`, `path`, `kind`, `checksum`, `created_by_event_id` |
| `AgentProposal` | 智能体提案 | `proposal_id`, `agent_id`, `proposal_type`, `content`, `evidence_refs` |
| `Critique` | 审查意见 | `critique_id`, `target_ref`, `issues`, `severity`, `recommendation` |
| `CouncilDecision` | 委员会阶段决议 | `decision_id`, `phase`, `selected_proposal_ids`, `rationale`, `next_action` |
| `Genome` | 可进化 harness 配置 | `version`, `agents`, `tools`, `memory`, `council`, `evolution` |

## 5. 最小 CLI 契约

| 命令 | 功能 | 示例 |
|---|---|---|
| `react-agent init` | 初始化本地目录和数据库 | `react-agent init` |
| `react-agent create-case` | 创建新任务 | `react-agent create-case --target "0.32,0.34" --dyes A,B,C` |
| `react-agent show-case` | 查看任务状态 | `react-agent show-case case_001` |
| `react-agent resume-case` | 使用用户数据恢复任务 | `react-agent resume-case case_001 --data data.csv` |
| `react-agent replay-case` | 从事件重放恢复黑板 | `react-agent replay-case case_001` |
| `react-agent evolve` | 触发 genome 进化评估 | `react-agent evolve --recent 10` |

## 6. 实现步骤

| 步骤 | 工程动作 | 验收 |
|---|---|---|
| 1 | 创建目录结构与 Python package | `pytest` 能发现测试目录 |
| 2 | 实现 `settings.py` 读取 YAML 配置 | 配置缺失时给出清晰错误 |
| 3 | 定义核心 Pydantic schema | schema 单测覆盖正常和异常输入 |
| 4 | 实现 case 工作区创建 | 创建 `cases/{case_id}/artifacts` |
| 5 | 实现最小 CLI | 可创建 case 并输出 `case_id` |
| 6 | 写入 `CASE_CREATED` 初始事件 | `events.jsonl` 中出现合法事件 |

## 7. 测试要求

| 测试 | 覆盖点 |
|---|---|
| `test_schema_case.py` | CIE 坐标、染料列表、状态枚举校验 |
| `test_settings.py` | 配置读取、默认值、非法配置 |
| `test_cli_create_case.py` | 创建 case、目录生成、初始事件 |
| `test_artifact_path_policy.py` | artifact 路径必须位于 case 工作区 |

## 8. 交付物

| 文件/模块 | 状态 |
|---|---|
| `src/schemas/*.py` | 必须完成 |
| `src/app/settings.py` | 必须完成 |
| `src/app/cli.py` | 最小可用 |
| `configs/app.yaml` | 必须完成 |
| `configs/genome.yaml` | 初始版本 |
| `tests/` | 基础单测 |

