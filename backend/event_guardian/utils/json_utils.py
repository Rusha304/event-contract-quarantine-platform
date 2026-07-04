from __future__ import annotations

from typing import Any

import orjson


def to_jsonable(value: Any) -> Any:
    return orjson.loads(orjson.dumps(value))
