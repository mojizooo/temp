# 子方案 06：染料配比优化引擎

## 1. 目标

实现从用户实验数据到候选染料浓度与比例的计算引擎。该模块负责光谱预处理、CIE 计算、混合模型拟合、候选配方搜索和置信度评估。

| 项 | 内容 |
|---|---|
| 输入 | 标准化 UV/Vis 或光谱数据、目标 CIE、染料约束 |
| 输出 | 一组或多组候选浓度、混合比例、预测 CIE、误差和置信度 |
| 成功标准 | 给定完整样例数据时，能自动输出结构化配方候选 |

## 2. 数据处理链路

| 步骤 | 输入 | 输出 |
|---|---|---|
| 光谱网格统一 | 原始波长数据 | 统一波长网格矩阵 |
| 异常值处理 | 光谱矩阵 | 清洗后矩阵 |
| 单染料响应建模 | 浓度-吸光度数据 | 每种染料响应函数 |
| 混合预测 | 染料浓度组合 | 混合光谱 |
| CIE 转换 | 混合光谱 | 预测 CIE xy/XYZ |
| 目标搜索 | 目标 CIE、约束 | 候选配方 |
| 置信评估 | 数据质量、残差、历史相似度 | confidence |

## 3. 初版模型

优先实现可解释、可调试的模型：

| 模型 | 说明 | 初版建议 |
|---|---|---|
| Beer-Lambert 线性近似 | 吸光度与浓度近似线性 | 必做 |
| 线性混合光谱 | 混合吸收为各染料加权和 | 必做 |
| 约束最小二乘 | 最小化 CIE 误差和约束惩罚 | 必做 |
| 网格粗搜 | 先粗略搜索可行区域 | 必做 |
| 非线性修正 | 加二次项或经验响应面 | 第二阶段 |
| 主动实验设计 | 根据不确定性建议新实验 | 第二阶段 |

## 4. 目标函数

建议总损失：

```text
loss = w_cie * cie_distance(predicted_cie, target_cie)
     + w_spectrum * spectral_residual
     + w_constraint * concentration_penalty
     + w_smooth * instability_penalty
```

| 项 | 说明 |
|---|---|
| `cie_distance` | 目标 CIE xy 距离或 Delta E |
| `spectral_residual` | 预测光谱与已知混合/验证数据的误差 |
| `concentration_penalty` | 浓度越界、比例不归一惩罚 |
| `instability_penalty` | 对噪声敏感或过拟合惩罚 |

## 5. 候选输出 Schema

```python
class FormulaCandidate(BaseModel):
    candidate_id: str
    dye_concentrations_mg_ml: dict[str, float]
    mixing_ratio: dict[str, float]
    predicted_cie_xy: tuple[float, float]
    target_cie_xy: tuple[float, float]
    target_cie_error: float
    confidence: float
    model_name: str
    model_params: dict
    evidence_artifact_ids: list[str]
    recommended_validation_experiment: dict | None = None
```

## 6. 置信度评估

| 因子 | 说明 |
|---|---|
| 数据覆盖度 | 是否覆盖所有染料、浓度、波长范围 |
| 重复实验一致性 | replicate 方差是否低 |
| 模型残差 | 单染料响应拟合质量 |
| 候选稳定性 | 相近输入扰动下配方是否稳定 |
| 历史相似度 | 是否有相似成功 case 支撑 |
| Critic 风险评分 | 委员会审查风险 |

## 7. 需要更多实验数据的判断

| 条件 | 动作 |
|---|---|
| 数据缺少某染料 | 请求补该染料单染料光谱 |
| 波长范围不足 | 请求补齐 380-700 nm 或说明当前范围限制 |
| 目标误差过大 | 建议扩大浓度范围或增加混合验证实验 |
| 模型不稳定 | 请求关键候选附近的小范围精细实验 |
| 偏振条件缺失 | 请求指定偏振角数据 |

## 8. 实现步骤

| 步骤 | 工程动作 | 验收 |
|---|---|---|
| 1 | 实现标准光谱矩阵构建 | 输入标准表输出矩阵 |
| 2 | 实现 CIE 计算 wrapper | 样例光谱输出稳定 CIE |
| 3 | 实现线性混合预测 | 给定比例输出混合光谱 |
| 4 | 实现网格粗搜 | 输出 top-k 候选 |
| 5 | 实现 scipy 精调 | 候选误差下降 |
| 6 | 实现置信度评分 | 输出解释性评分 |
| 7 | 实现需补数据判断 | 生成下一轮实验建议 |

## 9. 测试验收

| 测试 | 验收标准 |
|---|---|
| 单染料响应拟合 | 线性样例残差接近 0 |
| CIE 误差计算 | 同一输入误差为 0 |
| 配比搜索 | synthetic case 能找到接近真值 |
| 约束处理 | 浓度越界候选被排除 |
| 补数据建议 | 数据缺少 B 染料时明确请求 B |

