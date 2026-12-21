import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.join(HERE, "..", "samples", "business_case")


def read_csv(name):
    with open(os.path.join(CASE, name), "r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def check(ok, msg):
    print(("PASS" if ok else "FAIL") + " | " + msg)
    return ok


def main():
    orders = read_csv("orders.csv")
    items = read_csv("order_items.csv")
    refunds = read_csv("refunds.csv")
    products = read_csv("products.csv")

    nov_orders = [o for o in orders if o["order_date"].startswith("2026-11")]
    unique_ids = {o["order_id"] for o in nov_orders}
    gross = sum(float(o["gross_amount"]) for o in nov_orders if o["order_id"] in unique_ids and o["order_id"] not in [])
    # 去重：重复 order_id 只计一次
    seen = set()
    gross = 0.0
    for o in nov_orders:
        if o["order_id"] in seen:
            continue
        seen.add(o["order_id"])
        gross += float(o["gross_amount"])
    refund_nov = sum(float(r["refund_amount"]) for r in refunds if r["refund_date"].startswith("2026-11"))

    oct_orders = [o for o in orders if o["order_date"].startswith("2026-10")]
    seen2 = set()
    gross_oct = 0.0
    for o in oct_orders:
        if o["order_id"] in seen2:
            continue
        seen2.add(o["order_id"])
        gross_oct += float(o["gross_amount"])
    refund_oct = sum(float(r["refund_amount"]) for r in refunds if r["refund_date"].startswith("2026-10"))

    product_ids = [p["product_id"] for p in products]
    item_product_ids = {i["product_id"] for i in items}

    ok = True
    ok &= check(len(unique_ids) == 4 and gross == 2800.0, "11月去重后毛销售额=2800")
    ok &= check(refund_nov == 250.0 and gross - refund_nov == 2550.0, "11月净销售额=2550")
    ok &= check(gross_oct - refund_oct == 1500.0, "10月净销售额=1500")
    ok &= check(round((2550 - 1500) / 1500 * 100, 1) == 70.0, "环比=70%")
    ok &= check(product_ids.count("P2") == 2, "products 存在重复 product_id=P2")
    ok &= check("P4" not in product_ids and "P4" in item_product_ids, "order_items 引用缺失的 P4")
    print("业务样例一致性" + ("通过" if ok else "失败"))


if __name__ == "__main__":
    main()
