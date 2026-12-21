"""L1 metric: monthly CNY net sales by original order month.

Official definition (dataset_manifest.json / golden_results.json):
* net sales are attributed to the order's original month (order_created_at);
* only generator-internal, successfully-paid CNY orders count;
* merchandise amount is the post-discount line amount;
* successful refunds are attributed back to the original order month;
* no tax normalisation is performed.
"""

from __future__ import annotations

import pandas as pd


METRIC_COLUMNS = [
    "month",
    "eligible_paid_order_count",
    "gross_sales_cny_cents",
    "refunds_cny_cents_attributed_to_order_month",
    "net_sales_cny_cents",
]


def compute_monthly_net_sales(
    orders: pd.DataFrame,
    items: pd.DataFrame,
    payments: pd.DataFrame,
    refunds: pd.DataFrame,
) -> pd.DataFrame:
    """Compute the 24-month net sales table.

    ``orders`` / ``items`` / ``payments`` / ``refunds`` are expected to be the
    canonical frames produced by :func:`l1_loader.load_l1_tables`.
    """
    # Eligibility: distinct CNY orders with at least one successful internal payment.
    paid_cny = payments[
        (payments["payment_status"] == "SUCCESS") & (payments["currency"] == "CNY")
    ]
    eligible_order_ids = set(paid_cny["order_id"].drop_duplicates())

    elig_orders = orders[orders["order_id"].isin(eligible_order_ids)].copy()

    # Gross sales by order from post-discount line amounts.
    eligible_items = items[items["order_id"].isin(eligible_order_ids)]
    gross_by_order = eligible_items.groupby("order_id")["line_cents"].sum()
    elig_orders["gross_cents"] = (
        elig_orders["order_id"].map(gross_by_order).fillna(0).astype("Int64")
    )

    # Refunds for CNY orders, attributed to the order's original month.
    # Currency is taken from the order: one refund row carries a mutated
    # currency label while its order is CNY.
    refunds = refunds.merge(
        orders[["order_id", "order_month", "currency"]].rename(
            columns={"currency": "order_currency"}
        ),
        on="order_id",
        how="left",
    )
    cny_refunds = refunds[
        (refunds["refund_status"] == "SUCCESS") & (refunds["order_currency"] == "CNY")
    ].copy()
    cny_refunds["refund_cents"] = _to_cents(
        cny_refunds["refund_amount"], cny_refunds["amount_unit"]
    )
    refunds_by_month = cny_refunds.groupby("order_month")["refund_cents"].sum()

    monthly = (
        elig_orders.groupby("order_month")
        .agg(
            eligible_paid_order_count=("order_id", "nunique"),
            gross_sales_cny_cents=("gross_cents", "sum"),
        )
        .reset_index()
        .rename(columns={"order_month": "month"})
    )
    monthly["refunds_cny_cents_attributed_to_order_month"] = (
        monthly["month"].map(refunds_by_month).fillna(0).astype("Int64")
    )
    monthly["net_sales_cny_cents"] = (
        monthly["gross_sales_cny_cents"]
        - monthly["refunds_cny_cents_attributed_to_order_month"]
    )
    monthly["gross_sales_cny_cents"] = monthly["gross_sales_cny_cents"].astype("Int64")
    monthly["eligible_paid_order_count"] = monthly["eligible_paid_order_count"].astype(int)

    return monthly[METRIC_COLUMNS].sort_values("month").reset_index(drop=True)


def _to_cents(values: pd.Series, units: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(values, errors="coerce")
    factor = units.map({"MAJOR": 100, "MINOR": 1, "FEN": 1}).fillna(1)
    return (numeric * factor).round().astype("Int64")
