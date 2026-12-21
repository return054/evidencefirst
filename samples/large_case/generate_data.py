"""生成大规模、多类型脏数据的业务案例。

数据是确定性生成的（固定 seed），并且会同时产出 ground_truth.json，
用于独立验证 Analyst / Reviewer 的结论。

用法：
    python generate_data.py
    python generate_data.py --oct 20000 --nov 30000 --seed 7
"""

import argparse
import csv
import json
import os
import random
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))


def iso(day, month, hour=9, minute=0):
    return f"2026-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:00"


def fmt(value):
    return f"{value:.2f}"


def generate(n_oct, n_nov, n_products, seed):
    rng = random.Random(seed)

    # 商品主数据（truth）：P1..P{n_products}，后续注入重复行。
    product_truth = {
        f"P{i}": (f"产品{i}", rng.choice(["数码", "家居", "服装", "食品", "图书"]))
        for i in range(1, n_products + 1)
    }

    products = []
    for pid, (name, category) in product_truth.items():
        products.append({"product_id": pid, "product_name": name, "category": category})
    # 注入重复 product_id
    duplicate_product_ids = sorted(rng.sample(list(product_truth), 8))
    for pid in duplicate_product_ids:
        name, category = product_truth[pid]
        products.append({"product_id": pid, "product_name": name, "category": category})

    # 基础订单（Oct + Nov），保持原始顺序用于去重“保留首条”。
    base_orders = []
    order_seq = 1
    for month, n in ((10, n_oct), (11, n_nov)):
        for _ in range(n):
            oid = f"O-{order_seq:06d}"
            order_seq += 1
            day = rng.randint(1, 28)
            gross = round(rng.uniform(80, 6000), 2)
            status = "cancelled" if rng.random() < 0.03 else "paid"
            payment = "" if rng.random() < 0.04 else iso(day, month, rng.randint(8, 20), rng.randint(0, 59))
            base_orders.append({
                "order_id": oid,
                "order_date": f"2026-{month:02d}-{day:02d}",
                "gross_amount": fmt(gross),
                "status": status,
                "payment_time": payment,
            })

    # 订单明细。
    items = []
    item_seq = 1
    for order in base_orders:
        for _ in range(rng.randint(1, 4)):
            if rng.random() < 0.05:
                product_id = "PX-9999"  # 引用缺失的主数据
            else:
                product_id = f"P{rng.randint(1, n_products)}"
            quantity = rng.randint(1, 5)
            price_yuan = round(rng.uniform(10, 800), 2)
            if rng.random() < 0.08:
                unit = "fen"
                unit_amount = str(round(price_yuan * 100))
            else:
                unit = "yuan"
                unit_amount = fmt(price_yuan)
            items.append({
                "item_id": f"I-{item_seq:06d}",
                "order_id": order["order_id"],
                "product_id": product_id,
                "quantity": str(quantity),
                "unit_amount": unit_amount,
                "unit": unit,
            })
            item_seq += 1

    # 退款：同一订单可多笔；再注入关联孤儿。
    refunds = []
    refund_seq = 1
    for order in base_orders:
        if order["status"] != "paid" or rng.random() >= 0.08:
            continue
        month = int(order["order_date"][5:7])
        for _ in range(rng.randint(1, 3)):
            refunds.append({
                "refund_id": f"R-{refund_seq:06d}",
                "order_id": order["order_id"],
                "refund_date": f"2026-{month:02d}-{rng.randint(1, 28):02d}",
                "refund_amount": fmt(round(rng.uniform(5, max(10, float(order["gross_amount"]) * 0.4)), 2)),
            })
            refund_seq += 1

    # 注入：订单整行重复 + 冲突重复（同 id 不同金额，首条为准）。
    orders = []
    for order in base_orders:
        orders.append(order)
        roll = rng.random()
        if roll < 0.025:
            orders.append(dict(order))  # 完全一致的重复行
        elif roll < 0.035:
            conflict = dict(order)
            conflict["gross_amount"] = fmt(round(float(order["gross_amount"]) * rng.uniform(1.05, 1.3), 2))
            orders.append(conflict)

    # 注入：order_items / refunds 引用不存在的 order_id。
    all_order_ids = {o["order_id"] for o in orders}
    for item in items:
        if rng.random() < 0.015:
            item["order_id"] = "O-999999"
    for refund in refunds:
        if rng.random() < 0.04:
            refund["order_id"] = "O-999999"

    return {
        "orders": orders,
        "items": items,
        "refunds": refunds,
        "products": products,
        "all_order_ids": all_order_ids,
        "n_oct": n_oct,
        "n_nov": n_nov,
        "n_products": n_products,
        "seed": seed,
    }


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


def build_ground_truth(data):
    orders = data["orders"]
    items = data["items"]
    refunds = data["refunds"]
    products = data["products"]

    paid_order_ids = {o["order_id"] for o in orders if (o.get("status") or "paid") == "paid"}
    nov_paid = period_paid(orders, 11)
    oct_paid = period_paid(orders, 10)
    gross_nov, count_nov = gross_dedup(nov_paid)
    gross_oct, _ = gross_dedup(oct_paid)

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
    refund_excluded_nov = round(refund_nov_all - refund_nov, 2)
    net_nov = round(gross_nov - refund_nov, 2)
    net_oct = round(gross_oct - refund_oct, 2)
    mom = round((net_nov - net_oct) / net_oct * 100, 1) if net_oct else None

    order_counter = Counter(o["order_id"] for o in orders)
    duplicate_order_ids = sorted(k for k, v in order_counter.items() if v > 1)
    missing_payment = [o["order_id"] for o in orders if not (o.get("payment_time") or "").strip()]
    fen_items = [i["item_id"] for i in items if i.get("unit") == "fen"]
    product_ids = [p["product_id"] for p in products]
    item_product_ids = {i["product_id"] for i in items}
    missing_products = sorted(item_product_ids - set(product_ids))
    product_counter = Counter(product_ids)
    duplicate_products = sorted(k for k, v in product_counter.items() if v > 1)
    refund_counter = Counter(r["order_id"] for r in refunds)
    multi_refund_orders = sorted(k for k, v in refund_counter.items() if v > 1)
    all_order_ids = data["all_order_ids"]
    orphan_items = [i["item_id"] for i in items if i["order_id"] not in all_order_ids]
    orphan_refunds = [r["refund_id"] for r in refunds if r["order_id"] not in all_order_ids]
    refunds_on_nonpaid = [r["refund_id"] for r in refunds if r["order_id"] in all_order_ids and r["order_id"] not in paid_order_ids]
    cancelled_nov = sorted({o["order_id"] for o in orders if (o.get("order_date") or "").startswith("2026-11") and (o.get("status") or "paid") != "paid"})

    def sample(values, limit=50):
        return list(values[:limit])

    return {
        "period": {"start": "2026-11-01", "end": "2026-11-30"},
        "previous_period": {"start": "2026-10-01", "end": "2026-10-31"},
        "seed": data["seed"],
        "row_counts": {
            "orders": len(orders),
            "order_items": len(items),
            "refunds": len(refunds),
            "products": len(products),
        },
        "metrics": {
            "orders_unique_nov": count_nov,
            "gross_sales_nov_yuan": gross_nov,
            "refund_nov_yuan": refund_nov,
            "refund_nov_all_yuan": refund_nov_all,
            "refund_excluded_nov_yuan": refund_excluded_nov,
            "net_sales_nov_yuan": net_nov,
            "gross_sales_oct_yuan": gross_oct,
            "refund_oct_yuan": refund_oct,
            "net_sales_oct_yuan": net_oct,
            "mom_growth_pct": mom,
        },
        "quality_issues": {
            "duplicate_order_ids": {"count": len(duplicate_order_ids), "sample": sample(duplicate_order_ids)},
            "missing_payment_time_orders": {"count": len(missing_payment), "sample": sample(missing_payment)},
            "fen_amount_items": {"count": len(fen_items), "sample": sample(fen_items)},
            "missing_product_refs": {"count": len(missing_products), "sample": sample(missing_products)},
            "duplicate_product_ids": {"count": len(duplicate_products), "sample": sample(duplicate_products)},
            "multiple_refunds_orders": {"count": len(multi_refund_orders), "sample": sample(multi_refund_orders)},
            "orphan_order_items": {"count": len(orphan_items), "sample": sample(orphan_items)},
            "orphan_refunds": {"count": len(orphan_refunds), "sample": sample(orphan_refunds)},
            "refunds_on_nonpaid_orders": {"count": len(refunds_on_nonpaid), "sample": sample(refunds_on_nonpaid)},
            "cancelled_orders_nov": {"count": len(cancelled_nov), "sample": sample(cancelled_nov)},
        },
    }


def write_csv(path, fieldnames, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="生成大规模脏数据业务案例")
    parser.add_argument("--oct", type=int, default=4000)
    parser.add_argument("--nov", type=int, default=6000)
    parser.add_argument("--products", type=int, default=150)
    parser.add_argument("--seed", type=int, default=20261222)
    args = parser.parse_args()

    data = generate(args.oct, args.nov, args.products, args.seed)
    write_csv(os.path.join(HERE, "orders.csv"), ["order_id", "order_date", "gross_amount", "status", "payment_time"], data["orders"])
    write_csv(os.path.join(HERE, "order_items.csv"), ["item_id", "order_id", "product_id", "quantity", "unit_amount", "unit"], data["items"])
    write_csv(os.path.join(HERE, "refunds.csv"), ["refund_id", "order_id", "refund_date", "refund_amount"], data["refunds"])
    write_csv(os.path.join(HERE, "products.csv"), ["product_id", "product_name", "category"], data["products"])

    ground_truth = build_ground_truth(data)
    with open(os.path.join(HERE, "ground_truth.json"), "w", encoding="utf-8") as fh:
        json.dump(ground_truth, fh, ensure_ascii=False, indent=2)

    m = ground_truth["metrics"]
    print("已生成大规模脏数据案例：")
    print(f"  orders={ground_truth['row_counts']['orders']}  items={ground_truth['row_counts']['order_items']}  "
          f"refunds={ground_truth['row_counts']['refunds']}  products={ground_truth['row_counts']['products']}")
    print(f"  11月净销售额={m['net_sales_nov_yuan']}  10月={m['net_sales_oct_yuan']}  环比={m['mom_growth_pct']}%")
    print("  质量缺陷数量：", {k: v["count"] for k, v in ground_truth["quality_issues"].items()})


if __name__ == "__main__":
    main()
