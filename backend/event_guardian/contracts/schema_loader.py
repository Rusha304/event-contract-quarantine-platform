from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml


def load_schema_file(path: str | Path) -> dict[str, Any]:
    file_path = Path(path)
    text = file_path.read_text()
    if file_path.suffix in {".yaml", ".yml"}:
        return yaml.safe_load(text)
    return json.loads(text)
