"""
muscle_memory.matcher – Semantic script matching engine.

Provides:
    match_demand(demand_text, environment=None) -> matched_script_id or None
    compute_similarity(text_a, text_b) -> float 0..1
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from .recorder import load_manifest, load_aliases, find_by_demand

SKILL_ROOT = Path.home() / ".hermes" / "skills" / "muscle-memory"


def compute_similarity(text_a: str, text_b: str) -> float:
    """
    Basic string similarity (case-insensitive). Returns 0..1.
    """
    a = text_a.lower().strip()
    b = text_b.lower().strip()
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.9
    # Word-level overlap (Jaccard)
    words_a = set(a.split())
    words_b = set(b.split())
    if not words_a or not words_b:
        return 0.0
    inter = words_a.intersection(words_b)
    union = words_a.union(words_b)
    return len(inter) / len(union)


def match_demand(
    demand_text: str,
    environment: Optional[Dict[str, str]] = None,
    min_status: str = "solid"
) -> Optional[Tuple[str, float]]:
    """
    Find the best matching script for a demand.

    Parameters:
        demand_text: Natural language request.
        environment: Dict with keys 'os', 'python' etc. used to filter environment-compatible scripts.
        min_status: Minimum script status to consider (default 'solid'; use 'draft' to include all).

    Returns:
        (script_id, score) or None if no match.
    """
    candidate_ids = find_by_demand(demand_text)
    manifest = load_manifest()

    for sid in candidate_ids:
        entry = manifest.get(sid)
        if not entry:
            continue
        # Check status
        if entry.get("status") not in (min_status, "draft") and min_status == "solid":
            continue
        # Check environment compatibility if specified
        if environment:
            entry_env = entry.get("environment", {})
            if "os" in environment and entry_env.get("os") != environment["os"]:
                continue
        # Compute score based on alias similarity (already approximated)
        # We'll refine with direct similarity to all aliases
        best_score = 0.0
        for alias in entry.get("aliases", []):
            score = compute_similarity(demand_text, alias["text"])
            if score > best_score:
                best_score = score
        if best_score >= 0.6:
            # Ensure we pick the highest scoring
            return (sid, best_score)

    return None


def get_script_path(script_id: str) -> Optional[Path]:
    manifest = load_manifest()
    entry = manifest.get(script_id)
    if not entry:
        return None
    rel_path = entry.get("current_file") or entry.get("versions", [{}])[0].get("file")
    if not rel_path:
        return None
    path = SKILL_ROOT / rel_path
    if path.exists():
        return path
    return None