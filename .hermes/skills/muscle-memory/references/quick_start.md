## Muscle Memory – Quick Reference

### Core Idea
Capture successful LLM‑written scripts and reuse them without re‑reasoning.

### Three‑step Loop
1. **Capture** – After `execute_code` / `terminal` success → `capturer.capture_success(...)`
2. **Match & Call** – `match_demand(demand_text)` → run solid script if score ≥ 0.6
3. **Evolve** – Fail 1× → generate new script; Fail 2× → analyze & upgrade/replace

### Manifest Entry (minimal)
```json
{
  "id": "local_host_healthy",
  "domain": "system",
  "current_file": "system/local_host_healthy.py",
  "aliases": [{"text": "查看本机健康状况", "type": "exact"}],
  "success_count": 2,
  "status": "solid"
}
```

### Calling from Another Skill
```python
from muscle_memory.matcher import match_demand
sid, score = match_demand("检查机器负载")
if sid:
    path = get_script_path(sid)
    # execute_code(path.read_text())
```

### Failure Thresholds
- Single failure → immediate LLM rewrite (new script)
- Two failures within 24h → trigger `upgrader.analyze_failure` and create `v2` or new ID

### Integration Reminder
`anti-hallucination-protocol` may query muscle memory to ground final outputs in deterministic scripts.
