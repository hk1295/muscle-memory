"""
muscle_memory.recorder – Manifest and alias persistence / update.

Provides:
    record_success(entry)
    record_failure(script_id, error, demand, environment)
    increment_success(script_id)
    increment_failure(script_id)
    set_status(script_id, status)
    get_manifest()
    find_by_demand(text) -> list[script_id]

All changes are written to ~/.hermes/skills/muscle-memory/manifest.json
and semantic_alias.yaml.
"""

import json
import yaml
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional

SKILL_ROOT = Path.home() / ".hermes" / "skills" / "muscle-memory"
MANIFEST_PATH = SKILL_ROOT / "manifest.json"
ALIAS_PATH = SKILL_ROOT / "semantic_alias.yaml"


def _ensure_files():
    if not MANIFEST_PATH.exists():
        MANIFEST_PATH.write_text("{}")
    if not ALIAS_PATH.exists():
        ALIAS_PATH.write_text("aliases: []\n")


def load_manifest() -> Dict[str, Any]:
    _ensure_files()
    with open(MANIFEST_PATH, 'r') as f:
        return json.load(f)


def save_manifest(manifest: Dict[str, Any]):
    with open(MANIFEST_PATH, 'w') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)


def load_aliases() -> List[Dict[str, Any]]:
    _ensure_files()
    with open(ALIAS_PATH, 'r') as f:
        data = yaml.safe_load(f) or {}
    return data.get("aliases", [])


def save_aliases(aliases: List[Dict[str, Any]]):
    with open(ALIAS_PATH, 'w') as f:
        yaml.dump({"aliases": aliases}, f, allow_unicode=True, sort_keys=False)


def record_success(entry: Dict[str, Any]):
    """
    Insert a new script entry or merge with existing if ID collision (unlikely due to hash).
    """
    manifest = load_manifest()
    script_id = entry["id"]
    if script_id in manifest:
        existing = manifest[script_id]
        # Merge: keep earliest timestamps, sum success counts, union aliases
        entry["success_count"] = existing.get("success_count", 0) + 1
        entry["versions"] = existing.get("versions", []) + entry.get("versions", [])
        # Merge aliases without duplicates (by text)
        existing_aliases = {(a["text"], a["type"]) for a in existing.get("aliases", [])}
        new_aliases = entry.get("aliases", [])
        for alias in new_aliases:
            key = (alias["text"], alias["type"])
            if key not in existing_aliases:
                existing_aliases.add(key)
                existing["aliases"].append(alias)
        entry["aliases"] = existing.get("aliases", [])
        # Update last_success
        entry["last_success"] = datetime.utcnow().isoformat() + "Z"
        # Keep original created_at from earliest version
        entry["created_at"] = existing.get("created_at", entry["created_at"])
    else:
        entry["success_count"] = 1
        entry["fail_count"] = 0
        entry["last_success"] = datetime.utcnow().isoformat() + "Z"

    manifest[script_id] = entry
    save_manifest(manifest)
    # Also add alias to alias file if a demand is provided
    if entry.get("demand"):
        _add_alias(entry["demand"], script_id)


def record_failure(script_id: Optional[str], error: str, demand: str, environment: Dict[str, str]):
    """
    Record a failure for a script. If script_id is None, we create a placeholder entry
    to track demand failures that haven't yet been turned into a script.
    """
    manifest = load_manifest()
    if script_id and script_id in manifest:
        entry = manifest[script_id]
        entry["fail_count"] = entry.get("fail_count", 0) + 1
        entry["last_fail"] = datetime.utcnow().isoformat() + "Z"
        entry["last_error"] = error
        # If fail_count reaches 2 and status is solid, mark as deprecated
        if entry["fail_count"] >= 2 and entry.get("status") == "solid":
            entry["status"] = "deprecated"
            # Trigger upgrade (later via upgrader)
        manifest[script_id] = entry
    else:
        # Create a placeholder failure entry for demand analytics
        placeholder_id = f"fail_{hashlib.sha256(demand.encode()).hexdigest()[:12]}"
        if placeholder_id not in manifest:
            manifest[placeholder_id] = {
                "id": placeholder_id,
                "demand": demand,
                "environment": environment,
                "fail_count": 1,
                "last_fail": datetime.utcnow().isoformat() + "Z",
                "last_error": error,
                "status": "placeholder"
            }
        else:
            manifest[placeholder_id]["fail_count"] += 1
            manifest[placeholder_id]["last_fail"] = datetime.utcnow().isoformat() + "Z"
            manifest[placeholder_id]["last_error"] = error
    save_manifest(manifest)


def increment_success(script_id: str):
    manifest = load_manifest()
    if script_id in manifest:
        manifest[script_id]["success_count"] += 1
        manifest[script_id]["last_success"] = datetime.utcnow().isoformat() + "Z"
        # If >=2 successes, mark as solid unless deprecated
        if manifest[script_id]["success_count"] >= 2:
            if manifest[script_id].get("status") != "deprecated":
                manifest[script_id]["status"] = "solid"
        save_manifest(manifest)


def increment_failure(script_id: str, error: str):
    manifest = load_manifest()
    if script_id in manifest:
        entry = manifest[script_id]
        entry["fail_count"] += 1
        entry["last_fail"] = datetime.utcnow().isoformat() + "Z"
        entry["last_error"] = error
        if entry["fail_count"] >= 2 and entry.get("status") == "solid":
            entry["status"] = "deprecated"
        save_manifest(manifest)


def set_status(script_id: str, status: str):
    manifest = load_manifest()
    if script_id in manifest:
        manifest[script_id]["status"] = status
        save_manifest(manifest)


def get_manifest() -> Dict[str, Any]:
    return load_manifest()


def find_by_demand(text: str) -> List[str]:
    """
    Find script IDs whose aliases match the given text (exact or fuzzy).
    Returns list of IDs sorted by relevance (exact > fuzzy).
    """
    aliases = load_aliases()
    manifest = load_manifest()
    matches = []
    text_lower = text.lower()

    for alias in aliases:
        script_id = alias["script_id"]
        alias_text = alias["text"]
        alias_type = alias.get("type", "exact")
        similarity = alias.get("similarity", 1.0)

        if alias_text.lower() == text_lower:
            matches.append((script_id, 1.0, alias_type))
        elif alias_type == "fuzzy" and similarity >= 0.6:
            # Simple substring or word overlap heuristic
            if alias_text.lower() in text_lower or text_lower in alias_text.lower():
                matches.append((script_id, similarity, alias_type))

    # Deduplicate IDs, keep highest similarity
    best = {}
    for sid, sim, atype in matches:
        if sid not in best or sim > best[sid][0]:
            best[sid] = (sim, atype)

    # Sort by similarity descending, then by status (solid first)
    sorted_ids = sorted(best.keys(), key=lambda sid: (
        -best[sid][0],
        0 if manifest.get(sid, {}).get("status") == "solid" else 1
    ))
    return sorted_ids


def _add_alias(demand_text: str, script_id: str, alias_type: str = "exact", similarity: float = 1.0):
    aliases = load_aliases()
    # Avoid duplicate exact alias
    for a in aliases:
        if a["script_id"] == script_id and a["text"] == demand_text and a["type"] == alias_type:
            return
    aliases.append({
        "text": demand_text,
        "script_id": script_id,
        "type": alias_type,
        "similarity": similarity,
        "added_at": datetime.utcnow().isoformat() + "Z"
    })
    save_aliases(aliases)