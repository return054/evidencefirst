from __future__ import annotations
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from typing import Any

def _decimal(value):
    if value is None or isinstance(value,bool): return None
    try:
        if isinstance(value,str) and not value.strip(): return None
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None

def numeric_summary(records: list[dict[str, Any]], field: str) -> dict[str, Any]:
    values=[_decimal(row.get(field)) for row in records]
    usable=[v for v in values if v is not None]
    if not usable:
        return {"field":field,"count":0,"missing_or_non_numeric":len(records),"sum":None,"mean":None,"min":None,"max":None}
    total=sum(usable, Decimal("0"))
    return {"field":field,"count":len(usable),"missing_or_non_numeric":len(records)-len(usable),"sum":str(total),"mean":str(total/Decimal(len(usable))),"min":str(min(usable)),"max":str(max(usable))}

def group_aggregate(records: list[dict[str, Any]], *, group_by: str, value_field: str | None = None, operation: str = "count") -> list[dict[str, Any]]:
    allowed={"count","sum","mean","min","max"}
    if operation not in allowed: raise ValueError(f"Unsupported operation: {operation}")
    buckets=defaultdict(list)
    for row in records:
        buckets[str(row.get(group_by, "<NULL>"))].append(row)
    results=[]
    for group, rows in sorted(buckets.items(), key=lambda item:item[0]):
        if operation == "count":
            value=len(rows)
        else:
            if not value_field: raise ValueError("value_field is required for non-count operations")
            nums=[_decimal(r.get(value_field)) for r in rows]
            nums=[n for n in nums if n is not None]
            if not nums: value=None
            elif operation == "sum": value=str(sum(nums,Decimal("0")))
            elif operation == "mean": value=str(sum(nums,Decimal("0"))/Decimal(len(nums)))
            elif operation == "min": value=str(min(nums))
            else: value=str(max(nums))
        results.append({group_by:group,"operation":operation,"value_field":value_field,"value":value,"row_count":len(rows)})
    return results
