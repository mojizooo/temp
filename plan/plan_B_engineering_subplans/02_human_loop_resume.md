# 子方案 02：人类反馈闭环与断点恢复

## 1. 目标

实现“智能体提出实验数据需求 -> 用户异步做实验 -> 用户回来补交数据 -> 系统从断点恢复”的核心能力。该模块直接对应需求中最重要的长周期实验交互场景。

| 项 | 内容 |
|---|---|
| 输入 | 委员会生成的数据请求、用户上传数据 |
| 输出 | 挂起状态、恢复 token、数据校验报告、恢复后的黑板 |
| 成功标准 | 用户隔任意时间补交数据后，系统能准确接续到数据分析阶段 |

## 2. 用户等待对象

| 字段 | 说明 |
|---|---|
| `request_id` | 本次数据请求唯一编号 |
| `case_id` | 所属任务 |
| `required_artifacts` | 需要上传的文件类型和数量 |
| `schema` | 推荐 CSV/JSON 结构 |
| `unit_requirements` | 浓度、波长、吸收值等单位要求 |
| `experiment_matrix` | 染料、浓度、波长、偏振角矩阵 |
| `human_instructions` | 给用户看的实验说明 |
| `resume_token` | 恢复凭证 |
| `created_at` | 请求时间 |
| `status` | `open`, `partially_fulfilled`, `fulfilled`, `cancelled` |

## 3. 推荐用户数据格式

CSV 最小格式：

| 列名 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `dye_id` | 是 | `A` | 染料编号 |
| `concentration_mg_ml` | 是 | `0.1` | 浓度 |
| `wavelength_nm` | 是 | `380` | 波长 |
| `absorbance` | 是 | `0.235` | 吸光度或 UV 数据 |
| `polarization_angle_deg` | 否 | `0` | 偏振角 |
| `replicate_id` | 否 | `1` | 重复实验编号 |

JSON 最小格式：

```json
{
  "case_id": "case_001",
  "measurements": [
    {
      "dye_id": "A",
      "concentration_mg_ml": 0.1,
      "polarization_angle_deg": 0,
      "spectrum": [
        {"wavelength_nm": 380, "absorbance": 0.235}
      ]
    }
  ]
}
```

## 4. 挂起流程

| 步骤 | 系统行为 | 事件 |
|---|---|---|
| 1 | 委员会形成实验数据请求 | `USER_DATA_REQUESTED` |
| 2 | 保存当前黑板快照 | `BLACKBOARD_SLOT_UPDATED` |
| 3 | 生成 `resume_token` | `CASE_SUSPENDED` |
| 4 | case 状态改为 `awaiting_user_data` | `BLACKBOARD_SLOT_UPDATED` |
| 5 | 返回用户可执行实验说明 | 无需额外事件 |

## 5. 恢复流程

| 步骤 | 系统行为 | 失败处理 |
|---|---|---|
| 1 | 用户提供 `case_id` 或 `resume_token` | 找不到则列出最近挂起 case |
| 2 | 加载快照并校验事件链 | 快照坏则 replay |
| 3 | 注册用户上传 artifact | 路径越界或格式未知则拒绝 |
| 4 | 对照 `required_schema` 做数据校验 | 生成缺失项报告 |
| 5 | 若数据完整，写入 `USER_DATA_RECEIVED` | 进入 `data_validation` |
| 6 | 若数据不完整，保持挂起 | 更新 `partially_fulfilled` 状态 |

## 6. 数据完整性校验

| 校验 | 规则 |
|---|---|
| 文件格式 | 支持 CSV/JSON，其他格式先进入人工或转换分支 |
| 必填列 | 必须包含染料、浓度、波长、测量值 |
| 单位 | 必须明确浓度和波长单位 |
| 覆盖度 | 覆盖委员会要求的染料和浓度矩阵 |
| 波长范围 | 默认应覆盖 380-700 nm，可配置 |
| 数值合法性 | 浓度、波长、吸收值不能出现明显非法值 |
| 重复实验 | 如果要求 replicate，则检查每组数量 |

## 7. 用户可见输出模板

| 场景 | 输出内容 |
|---|---|
| 首次请求数据 | 实验矩阵、文件格式、字段说明、提交方式、`case_id` |
| 数据不完整 | 缺失染料、缺失浓度、缺失波长、格式错误的具体行 |
| 恢复成功 | 已接收文件、校验通过项、下一步将进入数据分析 |
| 最终完成 | 候选配方、误差、置信度、建议验证实验 |

## 8. 实现步骤

| 步骤 | 工程动作 | 验收 |
|---|---|---|
| 1 | 定义 `HumanDataRequest` schema | 能序列化到黑板 |
| 2 | 实现 resume token 生成与索引 | token 可查回 case |
| 3 | 实现 `suspend_case` | case 状态变为等待 |
| 4 | 实现用户 artifact 注册 | 保存 checksum 和来源 |
| 5 | 实现 CSV/JSON schema 校验 | 缺字段给出明确报告 |
| 6 | 实现 `resume_case` | 数据完整时进入下一阶段 |

## 9. 测试验收

| 测试 | 验收标准 |
|---|---|
| 完整数据恢复 | 上传合法 CSV 后 case 进入 `analyzing` |
| 缺字段恢复 | 缺 `wavelength_nm` 时保持挂起并输出缺失项 |
| token 恢复 | 只用 resume token 能定位 case |
| 快照损坏恢复 | 删除快照后仍能 replay 并恢复 |
| 多次补交 | 第一份部分数据、第二份补齐后能继续 |

