"""通用数据分析三 Agent：对任意 CSV，按自然语言问题产出结论报告。"""

import csv
import hashlib
import json
import os

import llm
from generic_analyst import infer_type


def _rows(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
        columns = reader.fieldnames or []
    return rows, columns


def infer_schema(rows, columns):
    schema = {}
    for col in columns:
        schema[col] = infer_type([r.get(col) for r in rows])
    return schema


def plan(question, schema, rows, context=""):
    numeric = [c for c, t in schema.items() if t == "numeric"]
    categorical = [c for c, t in schema.items() if t in ("categorical", "id")]
    date_cols = [c for c, t in schema.items() if t == "date"]
    prompt = (
        "你是数据分析规划器。给定一个 CSV 的列类型和用户问题，输出一个 JSON 分析计划，只输出 JSON。\n"
        f"列类型：{json.dumps(schema, ensure_ascii=False)}\n"
        f"可用数值列：{numeric}\n"
        f"可用分类/ID列：{categorical}\n"
        f"可用日期列：{date_cols}\n"
        f"总行数：{len(rows)}\n\n"
        "JSON 字段：objective（一句话目标）、analysis_type（只能是 group_compare/trend/top_n/correlation/summary 之一）、"
        "group_by（分类列名或 null）、metric（数值列名或数值列名数组）、aggregation（mean/sum/min/max/count）、"
        "top_n（整数，默认8）、sort（desc/asc）、time_col（日期列名或 null）。"
        "只能使用上面列出的列名。\n\n"
        f"用户问题：{question}"
    )
    if context:
        prompt += "\n\n用户提供的数据背景与条件（列含义、字段关系、业务规则，须遵守）：\n" + context
    for attempt in range(3):
        data = llm.json_chat(
            [{"role": "system", "content": prompt}, {"role": "user", "content": "请输出分析计划 JSON。"}],
            temperature=0,
        )
        if isinstance(data, dict) and data.get("analysis_type"):
            return data
        prompt += "\n上次输出不合法，请重新输出 JSON。"
    raise llm.LLMError("Planner 无法生成合法分析计划")


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _agg(values, aggregation):
    nums = [_num(v) for v in values if _num(v) is not None]
    if not nums:
        return None
    if aggregation == "sum":
        return round(sum(nums), 2)
    if aggregation == "min":
        return round(min(nums), 2)
    if aggregation == "max":
        return round(max(nums), 2)
    if aggregation == "count":
        return len(nums)
    return round(sum(nums) / len(nums), 2)


def _corr(xs, ys):
    if len(xs) < 3 or len(ys) != len(xs):
        return None
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if not vx or not vy:
        return None
    return round(cov / ((vx * vy) ** 0.5), 3)


def execute(rows, columns, schema, plan):
    metric = plan.get("metric")
    metrics = metric if isinstance(metric, list) else [metric]
    metrics = [m for m in metrics if m and m in columns]
    agg = plan.get("aggregation") or "mean"
    top_n = int(plan.get("top_n") or 8)
    sort = plan.get("sort") or "desc"
    results = []
    conclusion_draft = ""

    analysis_type = plan.get("analysis_type")
    if analysis_type == "group_compare" and plan.get("group_by") and metrics:
        group_col = plan["group_by"]
        m = metrics[0]
        grouped = {}
        for r in rows:
            key = r.get(group_col) or "(空)"
            grouped.setdefault(key, []).append(r.get(m))
        agg_rows = sorted(
            ({"group": k, "value": _agg(v, agg)} for k, v in grouped.items() if _agg(v, agg) is not None),
            key=lambda x: x["value"],
            reverse=sort == "desc",
        )
        results = agg_rows
        if agg_rows:
            top, bottom = agg_rows[0], agg_rows[-1]
            conclusion_draft = (
                f"按 {group_col} 分组，{m} 的{agg}值最高的是 {top['group']}（{top['value']}），"
                f"最低的是 {bottom['group']}（{bottom['value']}），共 {len(agg_rows)} 组。"
            )
    elif analysis_type == "trend" and plan.get("time_col") and metrics:
        time_col = plan["time_col"]
        m = metrics[0]
        daily = {}
        for r in rows:
            t = (r.get(time_col) or "")[:10]
            if not t:
                continue
            daily.setdefault(t, []).append(r.get(m))
        series = sorted(({"time": k, "value": _agg(v, agg)} for k, v in daily.items() if _agg(v, agg) is not None), key=lambda x: x["time"])
        results = series
        if series:
            peak = max(series, key=lambda x: x["value"])
            trough = min(series, key=lambda x: x["value"])
            conclusion_draft = (
                f"{time_col} 按天聚合，{m} 在 {series[0]['time']} 至 {series[-1]['time']} 间波动，"
                f"峰值 {peak['value']} 出现在 {peak['time']}，谷值 {trough['value']} 出现在 {trough['time']}。"
            )
    elif analysis_type == "top_n" and metrics:
        m = metrics[0]
        decorated = sorted(
            (
                {"record": r.get("record_id") or r.get(next((c for c in columns if "id" in c.lower()), columns[0])) or str(i), "value": _num(r.get(m)), **{c: r.get(c) for c in columns if c != m and c not in ("record_id",)}}
                for i, r in enumerate(rows)
                if _num(r.get(m)) is not None
            ),
            key=lambda x: x["value"],
            reverse=sort == "desc",
        )[:top_n]
        results = decorated
        if decorated:
            parts = "; ".join(f"{d['record']}={d['value']}" for d in decorated[:5])
            conclusion_draft = f"按 {m} 最高的 {len(decorated)} 条记录：{parts}。"
    elif analysis_type == "correlation" and len(metrics) >= 2:
        pairs = []
        for i, a in enumerate(metrics):
            for b in metrics[i + 1:]:
                xs = [_num(r.get(a)) for r in rows]
                ys = [_num(r.get(b)) for r in rows]
                ok = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
                if len(ok) < 3:
                    continue
                xc = [x for x, _ in ok]
                yc = [y for _, y in ok]
                c = _corr(xc, yc)
                pairs.append({"pair": f"{a} × {b}", "correlation": c})
        results = sorted([p for p in pairs if p["correlation"] is not None], key=lambda x: abs(x["correlation"]), reverse=True)
        if results:
            top = results[0]
            conclusion_draft = f"最强相关是 {top['pair']}（r={top['correlation']}）；其余：" + "；".join(f"{p['pair']}={p['correlation']}" for p in results[1:6])
    else:
        analysis_type = "summary"
        for c in columns:
            if schema.get(c) != "numeric":
                continue
            vals = [_num(r.get(c)) for r in rows if _num(r.get(c)) is not None]
            if vals:
                results.append({"column": c, "mean": round(sum(vals) / len(vals), 2), "min": round(min(vals), 2), "max": round(max(vals), 2), "count": len(vals)})
        conclusion_draft = f"共 {len(rows)} 行；数值列汇总已生成（{len(results)} 个字段）。"

    digest = hashlib.sha256()
    evidence = {"rows": len(rows), "columns": columns, "plan": plan, "results": results, "schema": schema}
    return {
        "analysis_type": analysis_type,
        "results": results,
        "conclusion_draft": conclusion_draft,
        "evidence": evidence,
        "schema": schema,
    }


def review(question, outcome, context=""):
    prompt = (
        "你是独立复核官。根据以下已核实的数据分析结果，判断结论是否被结果支持，并写一份面向用户的结论报告。"
        "只陈述结果支持的事实，不编造数字；数据不足以支持结论时用 BLOCKED。\n"
        "输出 JSON：{\"decision\":\"PASS\"或\"BLOCKED\", \"report\":\"Markdown 报告\"}\n\n"
        f"用户问题：{question}\n"
        f"分析结果：{json.dumps(outcome, ensure_ascii=False)}"
    )
    if context:
        prompt += "\n\n用户提供的数据背景与条件：\n" + context
    data = llm.json_chat(
        [{"role": "system", "content": prompt}, {"role": "user", "content": "请输出复核结论 JSON。"}],
        temperature=0,
    )
    return {
        "decision": data.get("decision") or "BLOCKED",
        "report": data.get("report") or "",
    }


def analyze(path, question, context=""):
    rows, columns = _rows(path)
    schema = infer_schema(rows, columns)
    p = plan(question, schema, rows, context)
    outcome = execute(rows, columns, schema, p)
    verdict = review(question, outcome, context)
    return {"plan": p, "outcome": outcome, "verdict": verdict}
