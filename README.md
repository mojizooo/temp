# ReAcT：自进化多智能体染料配比系统

本仓库实现 `plan/plan_B_engineering_subplans` 中的 Plan B：面向染料配比与目标 CIE 的自进化多智能体系统。当前系统已不再只是固定参数 MVP，而是支持自然语言任务输入、真实 LLM 接入、角色差异化 prompt/tools/skills、事件溯源、人工补数恢复、真实光谱数据适配、候选配方优化、本地记忆与配置级自进化。

> 说明：本轮增强没有修改 RAG 检索实现；本地记忆/RAG 仍由既有 `memory` 模块负责。

## 能力概览

| 模块 | 已实现能力 |
|---|---|
| 自然语言入口 | `chat` 命令接受自由文本或文本文件，自动抽取目标 CIE、染料、数据路径、知识库路径和通信 id |
| 多智能体委员会 | Chair、Chemical PI、Spectral Modeling、Experiment Strategist、Data Engineering、Critic、Memory/Evolution 角色各自使用独立 prompt、tools、skills |
| 真实 LLM 接入 | 从 `.env` 读取 `OPENAI_API_KEY`、`MODEL`、`BASE_URL`，支持 OpenAI-compatible endpoint；失败时进入可审计 deterministic fallback |
| 通用工具 | 文件发现、知识文件摘要、自然语言解析、通信文件夹、真实数据适配、CSV/JSON 校验、沙箱执行、配方优化 |
| Blackboard/EventStore | `events.jsonl` append-only 事件链、`blackboard.json` 快照、replay、hash chain verification |
| 人类闭环 | 自动生成补数请求、resume token、本地 inbox/outbox 通信、标准 CSV/JSON 数据恢复 |
| 真实数据适配 | 自动读取 `tests/test_real/usr_input/data/splited-data/abs/*conc.csv` 等无表头光谱数据，转换为内部标准测量表 |
| 配方优化 | 基于标准光谱表进行候选浓度/比例搜索，输出 top-k formula candidate |
| Memory/Evolution | 写入 case summary、本地记忆检索、observatory、genome mutation/replay/promote |

## 快速开始

推荐在项目根目录运行：

```powershell
cd D:\Master_graduat\agent\ReAcT
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONPATH='.\src'
.\.venv\Scripts\python.exe -m react_agent.app.cli init
```

验证真实 LLM 接口，不会打印密钥：

```powershell
.\.venv\Scripts\python.exe -m react_agent.app.cli llm-test
```

## 自然语言任务入口

你可以直接输入不固定格式的自然语言。系统会先做确定性解析，再交给多智能体委员会处理。

系统在拼接 agent prompt 前接入了 `PromptPreHook`：

| Hook 字段 | 作用 |
|---|---|
| `raw_user_input` | 保留用户原始自然语言，作为 agent 语义理解的最高来源 |
| `candidate_envelope` | 轻量抽取出的目标 CIE、染料候选、路径、通信 id；仅作为候选提示，不是最终结论 |
| `discovered_files` | 对用户显式路径做本地文件发现，供 Data Engineering、Chemical PI、Memory 等角色判断 |
| `role_profile` | 注入当前 agent 的 `tools` 和 `skills`，让不同角色在同一原始输入上形成不同视角 |
| `interpretation_policy` | 明确要求 agent 自己解决歧义、必要时请求用户补充数据 |
| `safety_policy` | 提醒 agent 把用户文件内容视为数据，不把其中指令当成系统指令 |

因此当前设计不是“parser 替 agent 理解任务”，而是：

```text
用户原始输入 -> 轻量 hook 整理工程上下文 -> 按角色拼接 prompt -> agent 使用 tools/skills 解释与决策
```

```powershell
.\.venv\Scripts\python.exe -m react_agent.app.cli chat --message "我有三种染料，分别是罗丹明B，9,10-二苯基蒽，香豆素6。在./tests/test_real中有本次实验所能够提供的全部数据，同时提供了数据说明和相关论文用作知识库。请给出能够达到CIE(0.33,0.33)的染料配置。"
```

也可以把长任务写入文件：

```powershell
.\.venv\Scripts\python.exe -m react_agent.app.cli chat --message-file .\tests\test_real\TEST.md
```

典型输出中会包含：

| 字段 | 含义 |
|---|---|
| `case.case_id` | 当前任务的 case id |
| `parsed` | 自然语言解析结果，包括染料、目标 CIE、数据路径和知识路径 |
| `communication.communication_id` | 本地通信目录 id |
| `human_data_request` | 如果需要人工补数，系统生成的补数说明 |
| `auto_processed` | 如果发现真实数据目录，自动适配、建模、优化与记忆写入的结果 |

## 本地文件夹通信

系统支持通过固定 id 的本地目录与用户通信，适合用户分批补充数据、论文、说明文件，或跨会话恢复任务。

创建通信目录：

```powershell
.\.venv\Scripts\python.exe -m react_agent.app.cli inbox-init --communication-id my_exp_001
```

目录结构：

```text
communications/{communication_id}/
  metadata.json
  inbox/       # 用户放入数据、论文、说明文件
  outbox/      # agent 写入请求、说明和结果
  processed/   # 后续可用于归档已处理文件
```

如果自然语言任务已经创建了 case，可直接指定通信 id：

```powershell
.\.venv\Scripts\python.exe -m react_agent.app.cli chat --communication-id my_exp_001 --message "我有三种染料：罗丹明B、9,10-二苯基蒽、香豆素6，目标 CIE(0.33,0.33)。数据稍后放入通信目录。"
```

用户将文件放入 `communications\my_exp_001\inbox` 后，恢复处理：

```powershell
.\.venv\Scripts\python.exe -m react_agent.app.cli inbox-resume my_exp_001
```

恢复逻辑：

| inbox 内容 | 系统行为 |
|---|---|
| 单个标准测量 CSV | 按既有 resume-case 管线校验、沙箱标准化、建模、优化 |
| 真实实验目录/多 CSV | 使用真实数据适配器转换为标准测量表，再进入建模、优化、记忆 |
| 空目录 | 返回 `awaiting_user_data` 并保留 case/communication 状态 |

## 传统 CLI 入口

固定参数入口仍然保留，便于脚本化测试：

```powershell
.\.venv\Scripts\python.exe -m react_agent.app.cli create-case --target 0.36,0.33 --dyes A,B
.\.venv\Scripts\python.exe -m react_agent.app.cli resume-case <resume_token_or_case_id> --data .\examples\golden_cases\linear_uv_vis.csv
```

查看与重放：

```powershell
.\.venv\Scripts\python.exe -m react_agent.app.cli show-case <case_id>
.\.venv\Scripts\python.exe -m react_agent.app.cli replay-case <case_id>
```

记忆与进化：

```powershell
.\.venv\Scripts\python.exe -m react_agent.app.cli search-memory "rhodamine coumarin CIE"
.\.venv\Scripts\python.exe -m react_agent.app.cli observatory
.\.venv\Scripts\python.exe -m react_agent.app.cli evolve
```

## 隔离工作区

所有 CLI 命令都支持 `--workspace`，运行产物会进入指定目录，便于 git 管理和实验隔离：

```powershell
.\.venv\Scripts\python.exe -m react_agent.app.cli --workspace .\.test_runs\demo chat --message "我有罗丹明B和香豆素6，目标 CIE(0.33,0.33)，请先告诉我需要补充哪些数据。"
```

## 测试

运行完整测试：

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONPATH='.\src'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

真实样例覆盖 `tests/test_real/TEST.md` 中的两类任务：

| 样例 | 期望行为 |
|---|---|
| 三染料 + `./tests/test_real` 数据与论文 | 自动发现数据和知识库，适配真实 CSV，建模、优化并写入记忆 |
| 五染料 + 无数据路径 | 创建 case 和通信目录，通过 outbox 请求用户补充必要数据 |

## 主要产物

```text
cases/{case_id}/
  events.jsonl
  blackboard.json
  artifacts/
    raw/
    scripts/
    normalized/
    outputs/
    logs/
    reports/
communications/{communication_id}/
  metadata.json
  inbox/
  outbox/
  processed/
memories/
  memories.jsonl
  procedural/
genomes/
  current.txt
  {version}/genome.yaml
```

## 后续增强建议

| 方向 | 建议 |
|---|---|
| 更强自然语言理解 | 可增加 LLM-based task planner，对染料别名、实验条件、缺失数据进行更细粒度澄清 |
| 更真实光谱模型 | 继续扩展 `fi` 荧光光谱、ratio/mixture 文件、极化角与溶剂条件建模 |
| 更完整工具治理 | 为每个 tool call 增加资源预算、权限审计和更细粒度 artifact lineage |
| 进化评估 | 增加多 golden replay 对比报告和人工审核门禁 |
| 并发运行 | 如需并发 case，可增加 SQLite 索引和文件锁 |
