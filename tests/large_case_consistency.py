"""校验大规模业务案例数据与 ground_truth.json 的一致性（离线，不需要 LLM）。"""

import csv
import json
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.join(HERE, "..", "samples", "large_case")


def read_csv(name):
    with open(os.path.join(CASE, name), "r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def check(ok, msg):
    print(("PASS" if ok else "FAIL") + " | " + msg)
    return ok


def period_paid(rows, month):
    prefix = f"2026-{month:02d}"
    return [r for r in rows if (r.get("order_date") or "").startswith(prefix) and (r.get("status") or "paid") == "paid"]


def gross_dedup(rows):
    seen = set()
    total = 0.0
    count = 0
    for row in rows:
        if row["order_id"] in seen:
            continue
        seen.add(row["order_id"])
        total += float(row["gross_amount"])
        count += 1
    return total, count


def main():
    orders = read_csv("orders.csv")
    items = read_csv("order_items.csv")
    refunds = read_csv("refunds.csv")
    products = read_csv("products.csv")

    with open(os.path.join(CASE, "ground_truth.json"), "r", encoding="utf-8") as fh:
        gt = json.load(fh)

    paid_order_ids = {o["order_id"] for o in orders if (o.get("status") or "paid") == "paid"}
    gross_nov, count_nov = gross_dedup(period_paid(orders, 11))
    gross_oct, _ = gross_dedup(period_paid(orders, 10))

    def refund_sum(month, valid_only):
        prefix = f"2026-{month:02d}"
        total = 0.0
        for r in refunds:
            if not (r.get("refund_date") or "").startswith(prefix):
                continue
            if valid_only and r.get("order_id") not in paid_order_ids:
                continue
            total += float(r["refund_amount"])
        return round(total, 2)

    refund_nov = refund_sum(11, valid_only=True)
    refund_oct = refund_sum(10, valid_only=True)
    refund_nov_all = refund_sum(11, valid_only=False)
    net_nov = round(gross_nov - refund_nov, 2)
    net_oct = round(gross_oct - refund_oct, 2)
    mom = round((net_nov - net_oct) / net_oct * 100, 1) if net_oct else None

    m = gt["metrics"]
    ok = True
    ok &= check(abs(gross_nov - m["gross_sales_nov_yuan"]) < 0.01, "11月毛销售额一致")
    ok &= check(abs(refund_nov - m["refund_nov_yuan"]) < 0.01, "11月退款额一致")
    ok &= check(abs(refund_nov_all - m["refund_nov_all_yuan"]) < 0.01, "11月全量退款额一致")
    ok &= check(abs((refund_nov_all - refund_nov) - m["refund_excluded_nov_yuan"]) < 0.01, "11月排除退款额一致")
    ok &= check(net_nov == m["net_sales_nov_yuan"], "11月净销售额一致")
    ok &= check(net_oct == m["net_sales_oct_yuan"], "10月净销售额一致")
    ok &= check(mom == m["mom_growth_pct"], "环比一致")
    ok &= check(count_nov == m["orders_unique_nov"], "11月去重订单量一致")

    order_counter = Counter(o["order_id"] for o in orders)
    refund_counter = Counter(r["order_id"] for r in refunds)
    product_counter = Counter(p["product_id"] for p in products)
    all_order_ids = set(order_counter)
    recomputed = {
        "duplicate_order_ids": sum(1 for v in order_counter.values() if v > 1),
        "missing_payment_time_orders": sum(1 for o in orders if not (o.get("payment_time") or "").strip()),
        "fen_amount_items": sum(1 for i in items if i.get("unit") == "fen"),
        "missing_product_refs": len({i["product_id"] for i in items} - {p["product_id"] for p in products}),
        "duplicate_product_ids": sum(1 for v in product_counter.values() if v > 1),
        "multiple_refunds_orders": sum(1 for v in refund_counter.values() if v > 1),
        "orphan_order_items": sum(1 for i in items if i["order_id"] not in all_order_ids),
        "orphan_refunds": sum(1 for r in refunds if r["order_id"] not in all_order_ids),
        "refunds_on_nonpaid_orders": sum(1 for r in refunds if r["order_id"] in all_order_ids and r["order_id"] not in paid_order_ids),
        "cancelled_orders_nov": len({o["order_id"] for o in orders if (o.get("order_date") or "").startswith("2026-11") and (o.get("status") or "paid") != "paid"}),
    }
    for key, value in recomputed.items():
        ok &= check(value == gt["quality_issues"][key]["count"], f"{key} 数量一致")

    ok &= check(len(orders) == gt["row_counts"]["orders"], "orders 行数一致")
    ok &= check(len(items) == gt["row_counts"]["order_items"], "order_items 行数一致")
    ok &= check(len(refunds) == gt["row_counts"]["refunds"], "refunds 行数一致")
    ok &= check(len(products) == gt["row_counts"]["products"], "products 行数一致")

    print("大规模业务案例一致性" + ("通过" if ok else "失败"))


if __name__ == "__main__":
    main()
