from __future__ import annotations

from pathlib import Path
from typing import Any


def write_html_report(path: Path, payload: dict[str, Any]) -> None:
    items = "".join(f"<li><strong>{key}</strong>: {value}</li>" for key, value in payload.get("summary", {}).items())
    actions = "".join(f"<li>{item}</li>" for item in payload.get("recommended_actions", []))
    html = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>{payload['title']}</title>
    <style>
      body {{ font-family: Arial, sans-serif; margin: 2rem; color: #0f172a; }}
      .card {{ background: #f8fafc; padding: 1rem 1.25rem; border-radius: 12px; }}
      code {{ white-space: pre-wrap; }}
    </style>
  </head>
  <body>
    <h1>{payload['title']}</h1>
    <p>Generated at: {payload['generated_at']}</p>
    <div class="card">
      <h2>Summary</h2>
      <ul>{items}</ul>
    </div>
    <h2>Recommended Actions</h2>
    <ul>{actions}</ul>
    <h2>Raw Appendix</h2>
    <code>{payload}</code>
  </body>
</html>
"""
    path.write_text(html)
