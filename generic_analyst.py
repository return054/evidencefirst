"""通用数据画像引擎：对任意 CSV 自动识别列类型并输出质量画像与统计。"""

import csv
import hashlib
import re
from collections import Counter

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?$")


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _is_num(v):
    return _num(v) is not None


def _nonempty(values):
    return [str(v).strip() for v in values if v is not None and str(v).strip() != ""]


def infer_type(values):
    clean = _nonempty(values)
    if not clean:
        return "empty"
    numeric = sum(1 for v in clean if _is_num(v))
    if numeric / len(clean) >= 0.95:
        return "numeric"
    date = sum(1 for v in clean if DATE_RE.match(v))
    if date / len(clean) >= 0.9:
        return "date"
    distinct = len(set(clean))
    ratio = distinct / len(clean)
    has_free_text = any(" " in v or len(v) > 40 for v in clean)
    idish = (not has_free_text) and ratio > 0.7
    if idish:
        return "id"
    if ratio <= 0.5:
        return "categorical"
    return "text"


def _stats(col_type, clean):
    stats = {}
    if col_type == "numeric":
        nums = sorted(_num(v) for v in clean if _is_num(v))
        n = len(nums)
        stats["sum"] = round(sum(nums), 4)
        stats["mean"] = round(sum(nums) / n, 4) if n else None
        stats["min"] = nums[0] if n else None
        stats["max"] = nums[-1] if n else None
        stats["median"] = round(nums[n // 2], 4) if n else None
        if n >= 4:
            q1 = nums[n // 4]
            q3 = nums[(3 * n) // 4]
            iqr = q3 - q1
            low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            outliers = [v for v in nums if v < low or v > high]
            stats["q1"] = round(q1, 4)
            stats["q3"] = round(q3, 4)
            stats["outliers"] = len(outliers)
    elif col_type == "date":
        stats["min"] = min(clean)
        stats["max"] = max(clean)
    return stats


def profile_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
        columns = reader.fieldnames or []

    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)

    column_profiles = []
    for col in columns:
        values = [r.get(col) for r in rows]
        clean = _nonempty(values)
        col_type = infer_type(values)
        missing = sum(1 for v in values if v is None or str(v).strip() == "")
        distinct = len(set(clean))
        column_profiles.append({
            "name": col,
            "type": col_type,
            "missing": missing,
            "missing_rate": round(missing / len(rows), 4) if rows else 0,
            "distinct": distinct,
            "duplicate_rate": round(1 - distinct / len(rows), 4) if rows else 0,
            "stats": _stats(col_type, clean),
            "top": [{"value": v, "count": c} for v, c in Counter(clean).most_common(8)],
        })

    row_counter = Counter(tuple(r.get(c) for c in columns) for r in rows)
    duplicate_rows = sum(c for c in row_counter.values() if c > 1)

    return {
        "rows": len(rows),
        "columns": columns,
        "sha256": digest.hexdigest(),
        "duplicate_rows": duplicate_rows,
        "column_profiles": column_profiles,
    }
