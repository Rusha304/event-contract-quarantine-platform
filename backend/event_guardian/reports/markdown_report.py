from __future__ import annotations

from pathlib import Path
from typing import Any


def write_markdown_report(path: Path, payload: dict[str, Any]) -> None:
    lines = [f"# {payload['title']}", "", f"Generated at: {payload['generated_at']}", "", "## Summary", ""]
    for key, value in payload.get("summary", {}).items():
        lines.append(f"- **{key.replace('_', ' ').title()}**: {value}")
    lines.extend(["", "## Recommended Actions", ""])
    for item in payload.get("recommended_actions", []):
        lines.append(f"- {item}")
    lines.extend(["", "## Details", "", "```json", str(payload), "```", ""])
    path.write_text("\\n".join(lines))
