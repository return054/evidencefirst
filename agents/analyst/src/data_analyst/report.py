from __future__ import annotations
import json
from pathlib import Path
from typing import Any

def write_json(path: str | Path, payload: Any):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(payload,ensure_ascii=False,indent=2,default=str)+"\n",encoding="utf-8")
    return path

def write_text(path: str | Path, text: str):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(text,encoding="utf-8")
    return path
