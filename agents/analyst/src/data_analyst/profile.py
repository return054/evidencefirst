from __future__ import annotations
from collections import Counter
from datetime import datetime
from typing import Any
import json

_NULL_STRINGS = {""}
def is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() in _NULL_STRINGS)

def _kind(value: Any) -> str:
    if value is None: return "null"
    if isinstance(value, bool): return "boolean"
    if isinstance(value, (int, float)): return "number"
    if isinstance(value, str): return "string"
    if isinstance(value, (list, tuple)): return "array"
    if isinstance(value, dict): return "object"
    return type(value).__name__

def _stable(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":"))

def profile_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        return {"record_count": 0, "field_count": 0, "fields": {}, "duplicate_row_count": 0, "warnings": ["Dataset is empty"]}
    fields = sorted({str(k) for row in records for k in row.keys()})
    field_stats={}
    for field in fields:
        values=[row.get(field) for row in records]
        non_missing=[v for v in values if not is_missing(v)]
        kinds=Counter(_kind(v) for v in non_missing)
        stat={"row_count":len(records), "missing_count":len(values)-len(non_missing), "non_missing_count":len(non_missing), "unique_count":len({_stable(v) for v in non_missing}), "observed_types":dict(kinds)}
        numeric=[]
        for value in non_missing:
            if isinstance(value, bool): continue
            if isinstance(value, (int,float)):
                numeric.append(float(value))
            elif isinstance(value, str):
                try: numeric.append(float(value.strip()))
                except ValueError: pass
        if numeric and len(numeric)==len(non_missing):
            stat["numeric"]={"min":min(numeric),"max":max(numeric),"mean":sum(numeric)/len(numeric)}
        field_stats[field]=stat
    row_fingerprints=[_stable(row) for row in records]
    counts=Counter(row_fingerprints)
    duplicate_rows=sum(c-1 for c in counts.values() if c>1)
    warnings=[]
    for field, stat in field_stats.items():
        if stat["missing_count"]:
            warnings.append(f"Field '{field}' has {stat['missing_count']} missing value(s)")
        if len(stat["observed_types"])>1:
            warnings.append(f"Field '{field}' has mixed observed types: {stat['observed_types']}")
    if duplicate_rows:
        warnings.append(f"Found {duplicate_rows} exact duplicate row(s)")
    return {"record_count":len(records),"field_count":len(fields),"fields":field_stats,"duplicate_row_count":duplicate_rows,"warnings":warnings}

def profile_to_markdown(profile: dict[str, Any]) -> str:
    lines=["# Data Profile", "", f"- Records: {profile.get('record_count',0)}", f"- Fields: {profile.get('field_count',0)}", f"- Exact duplicate rows: {profile.get('duplicate_row_count',0)}", "", "## Fields", "", "| Field | Missing | Unique | Observed types |", "|---|---:|---:|---|"]
    for name, stat in profile.get("fields",{}).items():
        lines.append(f"| {name} | {stat['missing_count']} | {stat['unique_count']} | {', '.join(stat['observed_types'].keys())} |")
    lines += ["", "## Warnings", ""] + ([f"- {w}" for w in profile.get("warnings",[])] or ["- None detected by the basic profiler."])
    return "\n".join(lines)+"\n"
