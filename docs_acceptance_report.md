# Plan B 完整系统验收报告

## 1. 路线图完成状态

| 里程碑 | 路线图目标 | 当前实现 |
|---|---|---|
| M0 | 工程骨架与 schema | 完成：`src/react_agent`、配置、CLI/API、核心 dataclass schema、依赖声明 |
| M1 | 黑板事件与恢复 | 完成：事件链、hash 校验、snapshot/replay、快照损坏恢复 |
| M2 | 人类反馈闭环 | 完成：实验请求、resume token、CSV/JSON 校验、多轮补交状态入口 |
| M3 | 多智能体委员会 | 完成：7 角色、batch LLM council、逐角色 fallback、Critic、vote、Chair decision |
| M4 | 沙箱与光谱处理 | 完成：ScriptPlan、静态扫描、受限执行、标准化数据、sandbox report、procedural memory |
| M5 | 配比优化 | 完成：光谱矩阵、可选 colour-science CIE、grid search、可选 scipy least-squares、候选报告 |
| M6 | Memory/RAG | 完成：JSONL + SQLite 混合记忆、词项相似检索、case/procedural/evolution memory |
| M7 | Harness Genome | 完成：genome loader、mutation batch、replay score、promote、rollback、evolution report |
| M8 | 验收材料 | 完成：golden CSV、bad schema、unittest、CLI 演示、LLM connectivity test |

## 2. 真实 LLM 接入

| 项 | 状态 |
|---|---|
| `.env` 键 | `OPENAI_API_KEY`、`MODEL`、`BASE_URL` |
| 客户端 | `src/react_agent/llm/client.py`，OpenAI-compatible `/chat/completions` |
| 实测模型 | `deepseek-v4-pro` |
| 实测命令 | `python -m react_agent.app.cli llm-test` |
| 实测结果 | 返回 `{"ok": true}`，未打印密钥 |
| 工程策略 | 默认 batch council；模型 JSON 失败或超时时进入可审计 fallback |

## 3. 环境

| 环境动作 | 结果 |
|---|---|
| conda `--no-plugins` | 普通 solver 配置失败，classic solver 超时 |
| `.venv` | 成功创建 |
| `.venv` 依赖安装 | 成功安装 `openai/pydantic/pyyaml/numpy/pandas/scipy/colour-science/scikit-learn` 等 |
| 推荐运行 | `.venv\Scripts\python.exe -m react_agent.app.cli ...` |

## 4. 测试

| 测试命令 | 结果 |
|---|---|
| `.venv\Scripts\python.exe -m unittest discover -s tests -v` | 6/6 通过 |
| `python -m react_agent.app.cli llm-test` | 真实 LLM 端口连通 |

## 5. 当前边界与可继续增强点

| 领域 | 当前能力 | 后续增强 |
|---|---|---|
| LLM 委员会 | batch 真实 LLM + fallback，避免长串行调用 | 为不同模型配置独立 prompt/token/timeout profile |
| RAG | SQLite + lexical hybrid | 可安装 `chromadb/faiss` 后切换向量召回 |
| CIE | `colour-science` 可用时自动使用 | 加真实 illuminant/observer/反射率校正配置 |
| 沙箱 | 静态扫描 + path confinement + timeout | OS 级进程隔离、job object、资源配额 |
| 自进化 | prompt/config/tool 参数级 mutation | 人工审核后的代码补丁进化 |
