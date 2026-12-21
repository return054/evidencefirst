from __future__ import annotations
import csv, json
from pathlib import Path
from typing import Any

class DataLoadError(RuntimeError):
    pass

def _normalise_headers(values):
    headers=[]
    seen={}
    for i, value in enumerate(values):
        name = str(value).strip() if value is not None else ""
        if not name:
            name = f"__unnamed_{i+1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}__dup{seen[name]}"
        else:
            seen[name] = 1
        headers.append(name)
    return headers

def load_records(path: str | Path, sheet_name: str | None = None) -> list[dict[str, Any]]:
    path = Path(path)
    if not path.exists() or not path.is_file():
        raise DataLoadError(f"Input file does not exist or is not a file: {path}")
    suffix = path.suffix.lower()
    try:
        if suffix == ".csv":
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.reader(handle)
                try: raw_headers = next(reader)
                except StopIteration: return []
                headers = _normalise_headers(raw_headers)
                rows=[]
                for line_no, values in enumerate(reader, start=2):
                    if not values or all(v == "" for v in values):
                        continue
                    if len(values) > len(headers):
                        raise DataLoadError(f"Row {line_no} has more values than header columns")
                    values = values + [None] * (len(headers)-len(values))
                    rows.append(dict(zip(headers, values)))
                return rows
        if suffix in {".json", ".jsonl"}:
            text = path.read_text(encoding="utf-8-sig")
            if suffix == ".jsonl":
                payload = [json.loads(line) for line in text.splitlines() if line.strip()]
            else:
                payload = json.loads(text)
                if isinstance(payload, dict) and isinstance(payload.get("records"), list):
                    payload = payload["records"]
            if not isinstance(payload, list) or any(not isinstance(row, dict) for row in payload):
                raise DataLoadError("JSON input must be a list of objects or an object containing a 'records' list")
            return payload
        if suffix in {".xlsx", ".xlsm"}:
            try:
                from openpyxl import load_workbook
            except ImportError as exc:
                raise DataLoadError("XLSX support requires openpyxl. Install requirements-excel.txt") from exc
            wb = load_workbook(path, read_only=True, data_only=True)
            try:
                if sheet_name:
                    if sheet_name not in wb.sheetnames:
                        raise DataLoadError(f"Worksheet not found: {sheet_name}; available: {wb.sheetnames}")
                    ws = wb[sheet_name]
                else:
                    ws = wb[wb.sheetnames[0]]
                iterator = ws.iter_rows(values_only=True)
                try: raw_headers = next(iterator)
                except StopIteration: return []
                headers = _normalise_headers(raw_headers)
                records=[]
                for row in iterator:
                    if row is None or all(v is None for v in row):
                        continue
                    values=list(row[:len(headers)])
                    if len(values)<len(headers): values += [None]*(len(headers)-len(values))
                    records.append({k: (v.isoformat() if hasattr(v, "isoformat") else v) for k,v in zip(headers,values)})
                return records
            finally:
                wb.close()
        raise DataLoadError(f"Unsupported input format: {suffix}")
    except DataLoadError:
        raise
    except Exception as exc:
        raise DataLoadError(f"Unable to read {path}: {type(exc).__name__}: {exc}") from exc
