"""Offline L1 net-sales recomputation entry point.

No LLM key is required. Run:

    python run_l1_case.py
    python run_l1_case.py --golden path/to/golden_results.json
    python run_l1_case.py --dataset-zip path/to/FGA_L1_Sample_Dataset_v1.0.0.zip
    python run_l1_case.py --out-json workspace/l1_result.json
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

import l1_loader
import l1_metrics


HERE = Path(__file__).resolve().parent
DEFAULT_DATASET_ZIP = Path(r"C:\Users\12437\Downloads\FGA_L1_Sample_Dataset_v1.0.0.zip")


def load_golden(source: str) -> dict[str, dict]:
    """Load golden months keyed by ``month`` from a JSON file or dataset zip."""
    path = Path(source)
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            data = json.loads(
                archive.read("FGA_L1_Sample_Dataset/private_eval/golden_results.json")
            )
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
    return {entry["month"]: entry for entry in data["months"]}


def compare_with_golden(monthly, golden: dict[str, dict]) -> bool:
    fields = [
        "eligible_paid_order_count",
        "gross_sales_cny_cents",
        "refunds_cny_cents_attributed_to_order_month",
        "net_sales_cny_cents",
    ]
    all_match = True
    print(f"{'month':8}{'count':>7}{'gross':>13}{'refunds':>13}{'net':>13}  verdict")
    for _, row in monthly.iterrows():
        month = row["month"]
        expected = golden.get(month)
        if expected is None:
            print(f"{month:8} golden month missing")
            all_match = False
            continue
        ok = all(int(row[f]) == expected[f] for f in fields)
        all_match = all_match and ok
        print(
            f"{month:8}{int(row['eligible_paid_order_count']):>7}"
            f"{int(row['gross_sales_cny_cents']):>13}"
            f"{int(row['refunds_cny_cents_attributed_to_order_month']):>13}"
            f"{int(row['net_sales_cny_cents']):>13}  {'OK' if ok else 'DIFF'}"
        )
    return all_match


def print_monthly(monthly) -> None:
    print(f"{'month':8}{'count':>7}{'gross':>13}{'refunds':>13}{'net':>13}")
    for _, row in monthly.iterrows():
        print(
            f"{row['month']:8}{int(row['eligible_paid_order_count']):>7}"
            f"{int(row['gross_sales_cny_cents']):>13}"
            f"{int(row['refunds_cny_cents_attributed_to_order_month']):>13}"
            f"{int(row['net_sales_cny_cents']):>13}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="FGA L1 offline net-sales recomputation")
    parser.add_argument("--raw-dir", type=str, default=None, help="raw CSV directory")
    parser.add_argument(
        "--golden",
        type=str,
        default=None,
        help="golden_results.json (or the dataset zip) for offline verification",
    )
    parser.add_argument(
        "--dataset-zip",
        type=str,
        default=None,
        help="dataset zip; implies golden comparison using its private_eval payload",
    )
    parser.add_argument("--out-json", type=str, default=None, help="write result JSON here")
    args = parser.parse_args()

    raw_dir = Path(args.raw_dir) if args.raw_dir else HERE / "raw"
    tables = l1_loader.load_l1_tables(raw_dir)
    monthly = l1_metrics.compute_monthly_net_sales(**tables)

    print_monthly(monthly)

    golden_source = args.golden or args.dataset_zip
    if golden_source is None and DEFAULT_DATASET_ZIP.exists():
        golden_source = str(DEFAULT_DATASET_ZIP)

    matched = None
    if golden_source:
        print(f"\nComparing against golden results: {golden_source}")
        golden = load_golden(golden_source)
        matched = compare_with_golden(monthly, golden)
        print("\nVERDICT:", "ALL 24 MONTHS MATCH" if matched else "MISMATCH FOUND")

    if args.out_json:
        out_path = Path(args.out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = monthly.to_dict(orient="records")
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nWrote {out_path}")

    return 0 if matched is None or matched else 1


if __name__ == "__main__":
    sys.exit(main())
