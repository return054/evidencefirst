from __future__ import annotations
import hashlib, json, sqlite3
from pathlib import Path
from typing import Any
from datetime import datetime, timezone

def _canonical(row: dict[str, Any]) -> str:
    return json.dumps(row, ensure_ascii=False, sort_keys=True, default=str, separators=(",", ":"))

def record_hash(row: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(row).encode("utf-8")).hexdigest()

def _index(records, key_field):
    index={}
    for i,row in enumerate(records, start=1):
        key=row.get(key_field)
        if key is None or str(key).strip()=="":
            raise ValueError(f"Missing primary key '{key_field}' at input row {i}")
        key=str(key)
        if key in index:
            raise ValueError(f"Duplicate primary key '{key}' in incoming batch")
        index[key]=row
    return index

def compare_records(old_records, new_records, key_field):
    old=_index(old_records,key_field)
    new=_index(new_records,key_field)
    added=[]; modified=[]; unchanged=[]; deleted=[]
    for key,row in new.items():
        if key not in old:
            added.append({"key":key,"after":row})
        elif record_hash(old[key]) != record_hash(row):
            modified.append({"key":key,"before":old[key],"after":row})
        else:
            unchanged.append({"key":key,"record":row})
    for key,row in old.items():
        if key not in new:
            deleted.append({"key":key,"before":row})
    return {"key_field":key_field,"added":added,"modified":modified,"deleted":deleted,"unchanged":unchanged,"counts":{"added":len(added),"modified":len(modified),"deleted":len(deleted),"unchanged":len(unchanged)}}

def upsert_sqlite(db_path: str | Path, dataset_id: str, records: list[dict[str, Any]], key_field: str, batch_id: str | None = None):
    """Transactional, idempotent UPSERT. Historical rows are retained; no physical deletes."""
    incoming=_index(records,key_field)
    now=datetime.now(timezone.utc).isoformat()
    batch_id=batch_id or now
    db_path=Path(db_path)
    db_path.parent.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(db_path)
    counts={"added":0,"modified":0,"unchanged":0}
    try:
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("""CREATE TABLE IF NOT EXISTS analyst_records (
            dataset_id TEXT NOT NULL, record_key TEXT NOT NULL, payload_json TEXT NOT NULL,
            payload_hash TEXT NOT NULL, first_seen_at TEXT NOT NULL, last_seen_at TEXT NOT NULL,
            last_batch_id TEXT NOT NULL, PRIMARY KEY(dataset_id, record_key))""")
        con.execute("""CREATE TABLE IF NOT EXISTS analyst_sync_runs (
            run_id INTEGER PRIMARY KEY AUTOINCREMENT, dataset_id TEXT NOT NULL, batch_id TEXT NOT NULL,
            started_at TEXT NOT NULL, completed_at TEXT, added_count INTEGER DEFAULT 0,
            modified_count INTEGER DEFAULT 0, unchanged_count INTEGER DEFAULT 0, status TEXT NOT NULL)""")
        cur=con.execute("INSERT INTO analyst_sync_runs(dataset_id,batch_id,started_at,status) VALUES(?,?,?,?)",(dataset_id,batch_id,now,"IN_PROGRESS"))
        run_id=cur.lastrowid
        for key,row in incoming.items():
            payload=_canonical(row); digest=record_hash(row)
            existing=con.execute("SELECT payload_hash FROM analyst_records WHERE dataset_id=? AND record_key=?",(dataset_id,key)).fetchone()
            if existing is None:
                con.execute("INSERT INTO analyst_records VALUES(?,?,?,?,?,?,?)",(dataset_id,key,payload,digest,now,now,batch_id))
                counts["added"]+=1
            elif existing[0] == digest:
                con.execute("UPDATE analyst_records SET last_seen_at=?, last_batch_id=? WHERE dataset_id=? AND record_key=?",(now,batch_id,dataset_id,key))
                counts["unchanged"]+=1
            else:
                con.execute("UPDATE analyst_records SET payload_json=?,payload_hash=?,last_seen_at=?,last_batch_id=? WHERE dataset_id=? AND record_key=?",(payload,digest,now,batch_id,dataset_id,key))
                counts["modified"]+=1
        con.execute("UPDATE analyst_sync_runs SET completed_at=?,added_count=?,modified_count=?,unchanged_count=?,status=? WHERE run_id=?",(datetime.now(timezone.utc).isoformat(),counts["added"],counts["modified"],counts["unchanged"],"COMPLETED",run_id))
        con.commit()
        return {"run_id":run_id,"dataset_id":dataset_id,"batch_id":batch_id,"status":"COMPLETED","counts":counts,"deleted_count":0,"note":"No records were physically deleted. Use compare_records to identify records absent from a later snapshot."}
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
