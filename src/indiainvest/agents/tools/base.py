"""Tool registry. Every tool returns data plus the source it came from."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Callable

import numpy as np
import pandas as pd


@dataclass
class Source:
    title: str
    url: str = ""
    as_of: str = ""

    def label(self) -> str:
        parts = [self.title]
        if self.as_of:
            parts.append(f"as of {self.as_of}")
        text = ", ".join(parts)
        return f"[{text}]({self.url})" if self.url else text


@dataclass
class ToolResult:
    data: Any
    sources: list[Source] = field(default_factory=list)
    error: str | None = None


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    func: Callable[..., ToolResult]
    group: str = "data"

    def schema(self) -> dict:
        return {"name": self.name, "description": self.description, "parameters": self.parameters}


REGISTRY: dict[str, Tool] = {}


def tool(name: str, description: str, properties: dict, required: list[str] | None = None,
         group: str = "data"):
    """Register a function as a tool the agents can call."""
    params = {"type": "object", "properties": properties, "required": required or []}

    def wrap(fn: Callable[..., ToolResult]) -> Callable[..., ToolResult]:
        REGISTRY[name] = Tool(name, description, params, fn, group)
        return fn
    return wrap


def _clean(obj: Any) -> Any:
    """Make values JSON-safe and compact (round floats, drop NaN)."""
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, pd.DataFrame):
        return _clean(obj.to_dict(orient="records"))
    if isinstance(obj, pd.Series):
        return _clean(obj.to_dict())
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        f = float(obj)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, 6) if abs(f) < 1e6 else round(f, 2)
    if isinstance(obj, (pd.Timestamp, datetime, date)):
        return obj.strftime("%Y-%m-%d")
    if obj is pd.NaT:
        return None
    return obj


def run_tool(name: str, args: dict) -> ToolResult:
    if name not in REGISTRY:
        return ToolResult(None, error=f"Unknown tool '{name}'.")
    try:
        return REGISTRY[name].func(**(args or {}))
    except TypeError as err:
        return ToolResult(None, error=f"Bad arguments for {name}: {err}")
    except Exception as err:  # data sources fail; the agent should hear why and adapt
        return ToolResult(None, error=f"{name} failed: {type(err).__name__}: {err}")


def to_text(result: ToolResult, source_ids: list[int]) -> str:
    """What the model reads: the data, plus numbered source ids it must cite."""
    if result.error:
        return json.dumps({"error": result.error})
    return json.dumps({"data": _clean(result.data),
                       "cite_as": [f"[{i}]" for i in source_ids]}, ensure_ascii=False)
