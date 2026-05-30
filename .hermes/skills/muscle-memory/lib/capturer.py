"""
muscle_memory.capturer – Capture successful code executions and persist them as reusable scripts.

Usage:
    from muscle_memory.capturer import capture_success

    capture_success(
        tool_name="execute_code",
        code="print('hello')",
        result={"output": "hello", "exit_code": 0},
        environment={"os": "linux", "python": "3.12"},
        demand="打印 Hello"
    )
"""

import json
import os
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from .recorder import record_success, record_failure
from .matcher import generate_script_name

SKILL_ROOT = Path.home() / ".hermes" / "skills" / "muscle-memory"
SCRIPTS_DIR = SKILL_ROOT / "scripts"


def _determine_domain(tool_name: str, code: str) -> str:
    """Map tool/code to a domain folder."""
    if "web_search" in tool_name or "http" in code.lower():
        return "web"
    if "bls" in code.lower() or "occupation" in code.lower():
        return "data"
    if "system" in tool_name or "subprocess" in code.lower():
        return "system"
    return "generic"


def _detect_environment() -> Dict[str, str]:
    """Return a minimal environment dict (os, python, shell)."""
    import platform
    return {
        "os": platform.system().lower(),
        "python": platform.python_version(),
        "shell": os.getenv("SHELL", "unknown")
    }


def capture_success(
    tool_name: str,
    code: str,
    result: Dict[str, Any],
    environment: Optional[Dict[str, str]] = None,
    demand: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
) -> str:
    """
    Capture a successful execution as a muscle-memory script.

    Returns the script_id of the stored entry.
    """
    # Validate success
    exit_code = result.get("exit_code", 1)
    output = result.get("output", "")
    if exit_code != 0:
        record_failure(
            tool_name=tool_name,
            code=code,
            result=result,
            demand=demand,
            environment=environment or {}
        )
        raise ValueError("Cannot capture unsuccessful execution (exit_code != 0)")

    # Generate deterministic ID based on content hash
    content_hash = hashlib.sha256(code.encode()).hexdigest()[:12]
    script_id = f"auto_{content_hash}"

    # Determine domain and file extension
    domain = _determine_domain(tool_name, code)
    if tool_name == "execute_code" or code.strip().startswith("python"):
        ext = ".py"
    elif tool_name == "terminal":
        ext = ".sh"
    else:
        ext = ".txt"

    filename = f"{script_id}{ext}"
    filepath = SCRIPTS_DIR / domain / filename
    filepath.parent.mkdir(parents=True, exist_ok=True)
    filepath.write_text(code)

    # Build entry
    entry = {
        "id": script_id,
        "domain": domain,
        "current_file": str(filepath.relative_to(SKILL_ROOT)),
        "tool_name": tool_name,
        "environment": environment or _detect_environment(),
        "demand": demand,
        "created_at": datetime.utcnow().isoformat() + "Z",
        "success_count": 1,
        "fail_count": 0,
        "status": "draft",  # not yet solid
        "aliases": [
            {"text": demand, "type": "exact", "added_at": datetime.utcnow().isoformat() + "Z"}
        ] if demand else [],
        "versions": [
            {
                "file": str(filepath.relative_to(SKILL_ROOT)),
                "status": "active",
                "created_at": datetime.utcnow().isoformat() + "Z"
            }
        ]
    }

    if metadata:
        entry.update(metadata)

    # Record
    record_success(entry)
    return script_id