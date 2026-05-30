# Muscle Memory（肌肉记忆）技能

## 概述

Muscle Memory 是一个**自演化脚本自动化库**，用于将 LLM 成功生成的程序代码固化为可重复调用的“肌肉动作”。通过两次成功验证后，后续相同需求直接调用脚本，无需 LLM 重新推理，从而大幅降低 Token 消耗、提升响应精度并实现系统自我进化。

---

## 核心问题

**重复编码**：每次出现类似需求（如“检查系统健康”、“提取 BLS 工资数据”），LLM 都要重新生成代码，导致：
- Token 浪费（每次 ≈200–500 tokens）
- 输出不一致性风险
- 重复劳动

**解决方案**  
将每次成功的脚本执行记录下来，建立“需求 → 脚本”索引。再次遇到相同或语义相近的需求时，直接运行已有脚本，仅保留轻量级匹配决策。

---

## 五大核心组件

```
muscle-memory/
├── lib/
│   ├── capturer.py      # 捕获成功的脚本执行并持久化
│   ├── matcher.py       # 语义匹配引擎（精确/模糊）
│   ├── recorder.py      # manifest.json 与 semantic_alias.yaml 管理
│   └── upgrader.py      # 失败分析 & 升级/替换决策
├── scripts/             # 存储的脚本（按域分类）
│   ├── system/          # 系统运维类
│   │   ├── local_host_healthy_linux.py
│   │   └── disk_usage_check.sh
│   ├── web/             # 网页搜索/数据抓取类
│   │   └── baidu_search.html
│   └── data/            # 职业/数据处理类
│       └── extract_wage_from_bls.py
├── manifest.json        # 所有脚本的元数据索引
├── semantic_alias.yaml  # 自然语言同义/近义映射
└── templates/           # 生成新脚本的模板（可选）
```

---

## 关键概念

| 术语 | 定义 |
|------|------|
| **脚本（Script）** | 可执行文件（`.py`, `.sh`, `.bat`），执行具体动作。 |
| **需求（Demand）** | 用户或 cron 的自然语言请求。 |
| **肌肉（Muscle）** | 成功次数 ≥2、状态为 `solid` 的脚本，可直接调用（绕过 LLM）。 |
| **别名（Alias）** | 一句自然语言及其对应脚本 ID，支持精确或模糊匹配。 |
| **失败（Failure）** | 脚本返回非零退出码，或输出校验未通过。 |
| **升级（Upgrade）** | 同一需求因源站/环境变化，生成新版本（如 `v2`），保留同一 ID。 |
| **替换（Replace）** | 需求发生偏移，创建全新脚本（新 ID），旧脚本标记为 `orphaned`。 |

---

## 工作流程

### 1. 捕获

当 LLM 生成并成功执行一段代码后，调用：

```python
from muscle_memory.capturer import capture_success

capture_success(
    tool_name="execute_code",
    code="import psutil; print(psutil.cpu_percent())",
    result={"output": "12.5", "exit_code": 0},
    environment={"os": "linux"},
    demand="查看 CPU 使用率"
)
```

系统会自动：
- 将代码保存为 `scripts/system/auto_<hash>.py`
- 在 `manifest.json` 创建条目
- 在 `semantic_alias.yaml` 添加一条精确别名

### 2. 匹配

当新需求出现时：

```python
from muscle_memory.matcher import match_demand

script_id, score = match_demand(
    demand_text="检查本机负载",
    environment={"os": "linux"},
    min_status="solid"  # 仅匹配已固化的肌肉
)
```

- 若命中，返回最佳脚本 ID 与相似度；
- 若未命中，返回 `None`，触发 LLM 重新生成。

### 3. 固化

同一脚本被成功调用 ≥2 次后：
- `manifest.json` 中 `status` 自动设为 `solid`；
- 后续需求无需 LLM，直接执行脚本。

### 4. 失败演化

#### 单次失败
- 立即触发 LLM 生成新脚本，保存为 `v2` 或新 ID；
- 当前调用回退到 LLM 临时方案；
- 旧脚本 `fail_count` +1。

#### 二次失败（24小时内）
- 调用 `upgrader.analyze_failure` 判断失败类型：
  - **源站变更**（网页改版） → `upgrade` 创建新版
  - **需求漂移**（语义不匹配） → `replace` 创建新脚本
  - **环境变化**（OS/Python） → `upgrade` 适配新版
- 更新 `manifest.json`，旧脚本标记 `deprecated`，新脚本进入孵化流程。

---

## 数据结构

### manifest.json 条目示例

```json
{
  "id": "auto_ab12cd34ef56",
  "domain": "system",
  "current_file": "system/auto_ab12cd34ef56.py",
  "tool_name": "execute_code",
  "environment": {"os": "linux", "python": "3.12"},
  "demand": "查看本机健康状况",
  "created_at": "2026-05-30T08:00:00Z",
  "success_count": 15,
  "fail_count": 0,
  "status": "solid",
  "aliases": [
    {"text": "查看本机健康状况", "type": "exact", "added_at": "..."},
    {"text": "系统运行报告", "type": "fuzzy", "similarity": 0.85}
  ],
  "versions": [
    {"file": "system/auto_ab12cd34ef56.py", "status": "active", "created_at": "..."}
  ]
}
```

### semantic_alias.yaml 片段

```yaml
aliases:
  - alias: "查看本机健康状况"
    script_id: "auto_ab12cd34ef56"
    similarity_threshold: 0.8
  - alias: "系统运行报告"
    script_id: "auto_ab12cd34ef56"
    similarity_threshold: 0.7
```

---

## 调用接口

### 其他技能/cron 调用示例

```python
from muscle_memory import match_and_run

result = match_and_run(
    demand="获取主机 CPU 和内存使用率",
    environment={"os": "linux"},
    fallback_to_llm=True
)
print(result)  # 脚本输出或 LLM 临时生成的结果
```

**参数说明**
| 参数 | 类型 | 说明 |
|------|------|------|
| `demand` | `str` | 自然语言需求 |
| `environment` | `dict` | 当前环境（os/python/shell） |
| `fallback_to_llm` | `bool` | 无匹配或失败时是否调用 LLM 生成新脚本 |

**返回值**：脚本执行 stdout 或 LLM 返回内容。

---

## 与 MWE（反幻觉协议）的关系

- **MWE** 负责确保 LLM 输出的事实真实性；
- **Muscle Memory** 负责将已验证的脚本固化为可复用资产。

二者协作：
1. MWE 在最终输出前可查询 muscle memory，若存在匹配脚本，优先使用脚本结果作为“事实锚点”。
2. Muscle memory 的脚本本身也被视为经过多次验证的“低幻觉风险”动作。

---

## 与 840 职业画像项目的整合

`occupation-knowledge-governance` 技能在处理 BLS Occupation 数据时：

1. **首次**：LLM 编写 `extract_wage_from_bls.py`，成功运行 → 肌肉记忆捕获；
2. **二次成功**：固化为 `solid`，后续职业自动调用，上下文仅需 1 行指令；
3. **BLS 改版**：脚本失败 → 单败触发新脚本生成，二次失败 → `upgrader` 判定为源站变更 → 生成 `v2` 并更新映射；
4. **结果**：840 个职业采集的 Token 开销从每职业 ≈30 行降至 ≈1 行（≈97% 节省），且具备自愈能力。

---

## 管理命令

### 查看所有肌肉脚本

```python
from muscle_memory.recorder import get_manifest
manifest = get_manifest()
for sid, entry in manifest.items():
    print(f"{sid} ({entry['status']}): {entry['demand']}")
```

### 手动触发脚本升级

```python
from muscle_memory.upgrader import apply_upgrade

new_id = apply_upgrade(
    script_id="auto_ab12cd34ef56",
    new_code="<new script content>",
    new_demand="更新后的需求描述",
    environment={"os": "linux"}
)
```

### 清理已废弃的脚本

```bash
# 查看状态为 deprecated 超过 30 天的脚本
jq 'to_entries[] | select(.value.status=="deprecated") | .key' ~/.hermes/skills/muscle-memory/manifest.json

# 删除物理文件（谨慎）
rm -rf ~/.hermes/skills/muscle-memory/scripts/system/auto_*.py
```

---

## 安全与权限

- 脚本存储在 `~/.hermes/skills/muscle-memory/scripts/`，权限 `700`（仅所有者可执行）。
- 仅 `status: solid` 的脚本可绕过 LLM 直接调用；`draft` 和 `deprecated` 仍需要 LLM 验证。
- 所有脚本执行均有日志记录，可通过 `journalctl -u hermes-agent` 或 `~/.hermes/logs/agent.log` 追溯。

---

## 最佳实践

1. **初期**：让 LLM 充分生成，不急于手动添加别名，系统自动积累。
2. **别名优化**：定期审查 `semantic_alias.yaml`，合并重复意图，添加同义表达。
3. **版本保留**：不要立即删除 `deprecated` 脚本，保留 30 天以备回滚。
4. **环境隔离**：不同 OS/环境自动产生不同版本，确保匹配时环境过滤生效。

---

## 故障排除

| 问题 | 检查点 |
|------|--------|
| 需求未命中肌肉 | `match_demand()` 返回值 `None` → 检查 `semantic_alias.yaml` 是否包含近义表达；检查 `manifest.json` 中脚本 `status` 是否为 `solid` |
| 脚本调用失败 | 查看 `agent.log` 中对应脚本的 stderr → 若为 `deprecated`，触发 upgrade 流程 |
| 未捕获成功脚本 | 确认调用 `capture_success()` 的位置是否在成功执行后；确保 `exit_code==0` 且输出校验通过 |
| 别名冲突 | 两条同名别名指向不同脚本 → 保留最相似的，删除或合并低分记录 |

---

## 总结

Muscle Memory 将 Hermes 从“每次重新思考”转变为“先看肌肉、少了再练”，实现：
- **Token 经济性**：固化后调用成本趋近于 0
- **输出确定性**：脚本 = 固定行为
- **系统演化**：失败驱动升级，保持库的活性

它是 Hermes 迈向“自进化智能体”的关键基础设施之一。
