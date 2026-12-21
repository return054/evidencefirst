from __future__ import annotations
from copy import deepcopy
from typing import Any
from .profile import is_missing, _stable

def clean_records(records: list[dict[str, Any]], *, trim_strings: bool = True, blank_to_none: bool = False, deduplicate: bool = False, dedupe_key: str | None = None):
    """Return (cleaned_records, audit). Input records are not mutated.

    No rows are removed unless deduplicate=True. Outliers and missing values are never
    automatically imputed or dropped.
    """
    output=[]
    audit={"input_count":len(records),"output_count":0,"trimmed_cells":0,"blank_to_none_cells":0,"duplicate_rows_removed":0,"rules":[]}
    seen=set()
    for row_index, original in enumerate(records, start=1):
        row=deepcopy(original)
        for key, value in list(row.items()):
            if trim_strings and isinstance(value,str):
                trimmed=value.strip()
                if trimmed != value:
                    audit["trimmed_cells"] += 1
                    row[key]=trimmed
                    value=trimmed
            if blank_to_none and isinstance(value,str) and value == "":
                row[key]=None
                audit["blank_to_none_cells"] += 1
        if deduplicate:
            fingerprint = _stable(row.get(dedupe_key)) if dedupe_key else _stable(row)
            if fingerprint in seen:
                audit["duplicate_rows_removed"] += 1
                continue
            seen.add(fingerprint)
        output.append(row)
    if trim_strings: audit["rules"].append("trim_strings")
    if blank_to_none: audit["rules"].append("blank_to_none")
    if deduplicate: audit["rules"].append("deduplicate:" + (dedupe_key or "exact_row"))
    audit["output_count"]=len(output)
    return output, audit
