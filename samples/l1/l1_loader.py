"""Loaders for the Future AGI L1 sample dataset.

The generator deliberately injects data-quality mutations (duplicate imports,
mixed amount units, mutated currency labels). This module keeps loading and
canonicalisation concerns in one place so metric code can stay simple.

Business keys and the canonical form used throughout:
* orders:    one row per order_id, REIMPORT rows dropped
* order_items: one row per item_id
* payments:  one row per (payment_id, transaction_id)
* refunds:   one row per refund_id
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd


DEFAULT_RAW_DIR = Path(__file__).resolve().parent / "raw"


def load_csv(name: str, raw_dir: Path | str | None = None) -> pd.DataFrame:
    """Read a raw CSV as strings, preserving empty cells."""
    raw_dir = Path(raw_dir) if raw_dir is not None else DEFAULT_RAW_DIR
    return pd.read_csv(raw_dir / f"{name}.csv", dtype=str, keep_default_na=False)


def to_cents(values: pd.Series, units: pd.Series) -> pd.Series:
    """Convert an amount column to integer cents.

    MAJOR means yuan (x100); MINOR and FEN both mean cents (x1).
    Returns ``Int64`` so empty/missing values stay NA.
    """
    numeric = pd.to_numeric(values, errors="coerce")
    factor = units.map({"MAJOR": 100, "MINOR": 1, "FEN": 1}).fillna(1)
    return (numeric * factor).round().astype("Int64")


def canonical_orders(orders: pd.DataFrame) -> pd.DataFrame:
    """One canonical row per order_id; REIMPORT duplicate imports are removed."""
    canonical = orders[~orders["source_batch"].str.endswith("-REIMPORT")]
    canonical = canonical.drop_duplicates(subset=["order_id"]).copy()
    canonical["order_month"] = canonical["order_created_at"].str[:7]
    return canonical


def canonical_items(items: pd.DataFrame) -> pd.DataFrame:
    """One row per item_id, with the post-discount line amount in cents."""
    canonical = items.drop_duplicates(subset=["item_id"]).copy()
    quantity = pd.to_numeric(canonical["quantity"], errors="coerce")
    unit_price = pd.to_numeric(canonical["unit_price_cents"], errors="coerce")
    discount = pd.to_numeric(canonical["discount_cents"], errors="coerce")
    # unit_price_cents / discount_cents are authoritative and always in cents.
    # amount_unit is sometimes mutated, so it is not trusted for line amounts.
    # |quantity| is used because negative quantities are mutation noise; the
    # line still represents a positive merchandise amount after discounts.
    canonical["line_cents"] = (unit_price * quantity.abs() - discount).round().astype("Int64")
    return canonical


def canonical_payments(payments: pd.DataFrame) -> pd.DataFrame:
    """One row per (payment_id, transaction_id)."""
    return payments.drop_duplicates(subset=["payment_id", "transaction_id"]).copy()


def canonical_refunds(refunds: pd.DataFrame) -> pd.DataFrame:
    """One row per refund_id."""
    return refunds.drop_duplicates(subset=["refund_id"]).copy()


def load_l1_tables(raw_dir: Path | str | None = None) -> dict[str, pd.DataFrame]:
    """Load and canonicalise the L1 tables used by the sales metric.

    Returns a dict with keys ``orders``, ``items``, ``payments``, ``refunds``.
    """
    return {
        "orders": canonical_orders(load_csv("orders", raw_dir)),
        "items": canonical_items(load_csv("order_items", raw_dir)),
        "payments": canonical_payments(load_csv("payments", raw_dir)),
        "refunds": canonical_refunds(load_csv("refunds", raw_dir)),
    }
