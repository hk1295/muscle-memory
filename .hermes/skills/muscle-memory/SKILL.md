---
name: muscle-memory
description: "肌肉记忆：将成功的 LLM 脚本固化为可复用资产，通过语义匹配与失败驱动演化实现自优化。"
aliases: ["muscle-memory", "肌肉记忆"]
auto_load: false
priority: P2
version: "1.1.0"
---

# Muscle Memory（肌肉记忆）技能

## 概述

肌肉记忆是一个**自演化脚本自动化库**，用于将 LLM 成功生成的程序代码固化为可重复调用的“肌肉动作”。当同一脚本成功执行≥2次后，后续相同或语义相近的需求将直接调用该脚本，无需 LLM 重新推理，从而实现 Token 消耗近零、响应速度提升、输出确定性保障以及系统自我进化。

## 核心问题

**重复编码与不确定性**  
每次出现类似需求（如“检查系统健康”、“提取 BLS 工资数据”），LLM 都要重新生成代码，导致：
- Token 浪费（每次约 200–500 tokens）
- 输出可能不一致（幻觉或细微差异）
- 重复劳动，效率低下

**本概念 vs 旧定义**  
早期 MWE（Meta-Wisdom Engine）中提到的“规则退化”和“缓存复用”是对此机制的**错误定义**。肌肉记忆不是 LLM 失效时的退化回退，而是 LLM **成功后的主动固化**；它不是缓存已有结果，而是保存可运行的**程序化动作**并通过语义索引复用。

## 解决方案

构建**捕获 → 索引 → 匹配 → 演化**的闭环：

1. **捕获** – LLM 成功执行脚本后，自动保存代码文件，记录需求与环境。
2. **索引** – 在 `manifest.json` 注册脚本元数据，在 `semantic_alias.yaml` 添加需求别名。
3. **匹配** – 新需求到来时，通过语义相似度检索匹配脚本；若找到且状态为 `solid`，直接执行。
4. **演化** – 脚本失败时：单败即生成新版，双败即分析并升级/替换，保持库的活性。

## 五大核心组件

```
muscle-memory/
├── lib/
│   ├── capturer.py      # 捕获成功执行并持久化脚本
│   ├── matcher.py       # 语义匹配引擎（精确/模糊）
│   ├── recorder.py      # manifest.json 与 semantic_alias.yaml 管理
│   └── upgrader.py      # 失败分析与升级/替换决策
├── scripts/             # 存储的脚本（按域分类）
│   ├── system/          # 系统运维类
│   ├── web/             # 网页抓取/搜索类
│   ├── data/            # 职业/数据处理类
│   └── generic/         # 通用脚本
├── manifest.json        # 所有脚本的元数据索引
├── semantic_alias.yaml  # 自然语言同义/近义映射
├── references/          # 扩展文档
│   └── mwe_distinction.md  # 与 MWE 概念的对比
└── templates/           # 生成新脚本的模板（如需）
```

## 关键术语

| 术语 | 定义 |
|------|------|
| **脚本（Script）** | 可执行文件（.py, .sh, .bat），完成具体动作。 |
| **需求（Demand）** | 用户或 cron 的自然语言请求。 |
| **肌肉（Muscle）** | 成功次数≥2且状态为 `solid` 的脚本，可直接调用（绕过 LLM）。 |
| **别名（Alias）** | 一句自然语言及其对应脚本ID，支持精确或模糊匹配。 |
| **失败（Failure）** | 脚本返回非零退出码，或输出校验未通过。 |
| **升级（Upgrade）** | 同一需求因源站/环境变化，生成新版本（如 v2），保留同一ID。 |
| **替换（Replace）** | 需求发生偏移，创建全新脚本（新ID），旧脚本标记为 `orphaned`。 |

## 工作流程

### 1. 捕获

当 LLM 成功执行一段代码后，调用 `capture_success(...)`，系统会自动：
- 将代码保存为 `scripts/<domain>/<script_id>.<ext>`
- 在 `manifest.json` 创建或更新条目
- 在 `semantic_alias.yaml` 添加一条精确别名

示例：

```python
from muscle_memory.lib.capturer import capture_success

capture_success(
    tool_name="execute_code",
    code="import psutil; print(psutil.cpu_percent())",
    result={"output": "12.5", "exit_code": 0},
    environment={"os": "linux"},
    demand="查看 CPU 使用率"
)
```

### 2. 匹配

```python
from muscle_memory.lib.matcher import match_demand

match_result = match_demand(
    demand_text="检查本机负载",
    environment={"os": "linux"},
    min_status="solid"  # 仅匹配已固化的肌肉
)
if match_result:
    script_id, score = match_result
    # 执行脚本
```

### 3. 固化

同一脚本被成功调用≥2次后：
- `manifest.json` 中 `status` 自动设为 `solid`
- 后续需求精确匹配时直接运行，不经过 LLM

### 4. 失败演化

- **单次失败**：立即触发 LLM 生成新脚本（升级或替换），当前调用回退到 LLM 临时方案。旧脚本 `fail_count`+1。
- **二次失败（24小时内）**：`upgrader` 分析失败类型（源站变更/需求漂移/环境变化），决定是 `upgrade`（同一ID发新版）还是 `replace`（新ID），并更新映射。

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

## 调用接口

### 高层函数 `match_and_run`（建议自行实现）

```python
from muscle_memory.lib.matcher import match_demand, match_and_execute

def match_and_run(demand, environment=None, fallback_to_llm=True, llm_generator=None):
    """
    尝试匹配并执行脚本，若未命中或失败且 fallback_to_llm 为 True，则调用 llm_generator 生成新脚本。
    """
    match = match_demand(demand, environment=environment)
    if match:
        script_id, score = match
        return match_and_execute(script_id, environment=environment)
    if fallback_to_llm and llm_generator:
        return llm_generator(demand, environment)
    raise RuntimeError(f"未找到匹配的脚本: {demand}")

# 使用示例
result = match_and_run(
    demand="获取主机 CPU 和内存使用率",
    environment={"os": "linux"},
    fallback_to_llm=True,
    llm_generator=lambda d, env: llm.generate_code(d)  # 伪代码
)
print(result)
```

### 参数说明

| 参数 | 类型 | 说明 |
|------|------|------|
| `demand` | str | 自然语言需求 |
| `environment` | dict | 当前环境（os/python/shell） |
| `fallback_to_llm` | bool | 无匹配或失败时是否调用 LLM 生成新脚本 |

### 返回值
脚本执行 stdout 或 LLM 返回内容。

## 与 MWE（反幻觉协议）的关系

- **MWE** 确保 LLM 输出的事实真实性，关注**推理过程的锚定与验证**。
- **肌肉记忆** 关注**成功动作的固化与复用**，提供确定性执行路径。

二者可互补：
- MWE 可查询肌肉记忆库，用脚本结果作为“地面真理”锚点。
- 肌肉记忆的脚本本身是多 LLM 验证的成果，幻觉风险极低。

**重要区别**：MWE 中的“规则退化”是 LLM 失效时的回退，而肌肉记忆是 LLM 成功后的主动学习；“缓存复用”仅指结果缓存，肌肉记忆保存的是可执行程序并支持语义匹配与演化。

## 与 840 职业画像项目的整合

`occupation-knowledge-governance` 在处理 BLS 数据时：

1. **首次**：LLM 编写 `extract_wage_from_bls.py`，成功 → 肌肉记忆捕获。
2. **二次成功**：固化为 `solid`，后续职业自动调用，上下文仅需 1 行指令。
3. **BLS 改版**：脚本失败 → 单败触发新脚本生成，二次失败 → `upgrader` 判定为源站变更 → 生成 `v2` 并更新映射。
4. **结果**：840 职业采集的 Token 开销从每职业≈30 行降至≈1 行（节省97%+），且具备自愈能力。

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

### 清理已废弃脚本

```bash
# 查看状态为 deprecated 超过 30 天的脚本
jq 'to_entries[] | select(.value.status=="deprecated") | .key' ~/.hermes/skills/muscle-memory/manifest.json

# 删除物理文件（谨慎）
rm -rf ~/.hermes/skills/muscle-memory/scripts/system/auto_*.py
```

## 安全与权限

- 脚本存储在 `~/.hermes/skills/muscle-memory/scripts/`，权限 `700`（仅所有者可执行）。
- 仅 `status: solid` 的脚本可绕过 LLM 直接调用；`draft` 和 `deprecated` 仍需 LLM 验证。
- 所有脚本执行均有日志记录，可在 `~/.hermes/logs/agent.log` 追溯。

## 最佳实践

1. **初期**：让 LLM 充分生成，不急于手动添加别名，系统自动积累。
2. **别名优化**：定期审查 `semantic_alias.yaml`，合并重复意图，添加同义表达。
3. **版本保留**：不要立即删除 `deprecated` 脚本，保留30天以备回滚。
4. **环境隔离**：不同OS/环境自动产生不同版本，匹配时环境过滤生效。

## 故障排除

| 问题 | 检查点 |
|------|--------|
| 需求未命中肌肉 | `match_demand()` 返回 None → 检查 `semantic_alias.yaml` 是否包含近义表达；检查 `manifest.json` 中状态是否为 `solid` |
| 脚本调用失败 | 查看 `agent.log` 中对应脚本的 stderr → 若为 `deprecated`，触发 upgrade 流程 |
| 未捕获成功脚本 | 确认调用 `capture_success()` 是否在成功执行后；确保 `exit_code==0` 且输出校验通过 |
| 别名冲突 | 两条同名别名指向不同脚本 → 保留最相似，删除或合并低分记录 |

## 总结

肌肉记忆将 Hermes 从“每次重新思考”转变为“先看肌肉、无则学习”，实现：
- **Token 经济性**：固化后调用成本趋近于0
- **输出确定性**：脚本 = 固定行为
- **系统演化**：失败驱动升级，保持库的活性

它是Hermes迈向“自进化智能体”的关键基础设施之一。