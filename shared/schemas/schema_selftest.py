import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMAS = ["task", "analysis", "review", "evidence", "dispute"]

POSITIVE = {
    "task": {
        "protocol_version": "1.0.0",
        "task_id": "TASK-20261222-0001",
        "task_version": "1.0.0",
        "created_at": "2026-12-22T09:00:00+09:00",
        "created_by": "Planner Agent",
        "objective": "分析销售数据",
        "source_files": ["sales.csv"],
        "scope": {"included": ["sales.csv"], "excluded": ["生产库"]},
        "authorization": {"max_level": "L1", "allowed_actions": ["读文件"], "prohibited_actions": ["写生产"]},
        "execution_steps": [{
            "step_id": "STEP-001", "title": "读取数据", "owner": "Analyst Agent",
            "objective": "读 sales.csv", "authorization_level": "L1",
            "required_evidence": ["E1"],
            "acceptance_criteria": [{
                "criterion_id": "AC-001", "description": "文件可读", "requirement_level": "MUST",
                "verification_method": "检查", "pass_condition": "可读"
            }],
            "initial_status": "NOT_STARTED"
        }],
        "acceptance_criteria": [{
            "criterion_id": "AC-001", "description": "完成分析", "requirement_level": "MUST",
            "verification_method": "复核", "pass_condition": "证据齐全"
        }],
        "handoff": {"target": "Analyst Agent"}
    },
    "analysis": {
        "protocol_version": "1.0.0", "task_id": "TASK-20261222-0001", "task_version": "1.0.0",
        "analysis_version": "1.0.0", "analyst": "Analyst Agent", "submitted_at": "2026-12-22T10:00:00+09:00",
        "execution_status": "COMPLETED", "step_results": [{"step_id": "STEP-001", "status": "SUCCEEDED"}],
        "findings": [{
            "finding_id": "FIND-001", "title": "销售总量", "classification": "FACT",
            "conclusion_status": "CONFIRMED", "description": "总销售额为 X", "evidence_ids": ["EVD-001"]
        }],
        "evidence_references": ["EVD-001"], "conclusion": "分析完成", "handoff_to_reviewer": True
    },
    "review": {
        "protocol_version": "1.0.0", "task_id": "TASK-20261222-0001", "task_version": "1.0.0",
        "analysis_version": "1.0.0", "review_version": "1.0.0", "reviewer": "Reviewer Agent",
        "reviewed_at": "2026-12-22T11:00:00+09:00", "decision": "PASS",
        "checks": [{"check_id": "EVIDENCE-CHECK", "status": "PASS"}],
        "findings": [], "final_answer": "通过"
    },
    "evidence": {
        "evidence_id": "EVD-001", "task_id": "TASK-20261222-0001", "evidence_type": "E1",
        "source": "sales.csv", "source_location": "cases/DA-001-sales/data/sales_sample.csv",
        "collected_at": "2026-12-22T10:00:00+09:00", "collection_method": "读取",
        "raw_reference": "sales_sample.csv", "integrity_status": "NOT_HASHED",
        "verification_status": "VERIFIED", "description": "原始销售数据"
    },
    "dispute": {
        "dispute_id": "DISPUTE-001", "task_id": "TASK-20261222-0001", "task_version": "1.0.0",
        "analysis_version": "1.0.0", "review_version": "1.0.0", "initiated_by": "Planner Agent",
        "initiated_at": "2026-12-22T12:00:00+09:00", "challenged_findings": ["FIND-001"],
        "dispute_reason": "证据理解有误", "status": "OPEN"
    },
}


def top_level_required_ok(instance, schema):
    required = schema.get("required", [])
    for key in required:
        if key not in instance:
            return False, f"缺少必填字段 {key}"
    properties = schema.get("properties", {})
    for key, prop in properties.items():
        if key in instance and "enum" in prop and instance[key] not in prop["enum"]:
            return False, f"{key} 值不在枚举中: {instance[key]}"
        if key in instance and prop.get("const") is not None and instance[key] != prop["const"]:
            return False, f"{key} 不等于 const {prop['const']}"
    return True, ""


def main():
    passed = True
    for name in SCHEMAS:
        path = os.path.join(HERE, name + ".schema.json")
        with open(path, "r", encoding="utf-8") as fh:
            schema = json.load(fh)
        ok, msg = top_level_required_ok(POSITIVE[name], schema)
        if ok:
            ok_neg, _ = top_level_required_ok({}, schema)
            if not ok_neg:
                print(f"PASS | {name} 正例通过，反例正确拒绝")
            else:
                print(f"FAIL | {name} 空对象未被拒绝")
                passed = False
        else:
            print(f"FAIL | {name}: {msg}")
            passed = False
    print("Schema 自检" + ("通过" if passed else "失败"))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
