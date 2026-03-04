#!/usr/bin/env python3
"""
Load Scendar Payroll Activity Details CSV into public.fin_payroll_hrs.
Usage:
  python scripts/load_payroll_hrs.py <path_to_csv>
  python scripts/load_payroll_hrs.py --csv-out out.csv <path_to_csv>   # write CSV instead of inserting
Requires: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_ANON_KEY) in env for insert.
CSV format: header row "Employee,Pay Item Type,Pay Item,Date,Units"; data rows have all 5 columns;
  skip rows where Pay Item Type is "Total Earnings" or empty, or Units is not numeric.
"""
import csv
import os
import sys
from datetime import datetime
from pathlib import Path

try:
    from supabase import create_client
except ImportError:
    create_client = None

BATCH_SIZE = 500
DATE_FMT = "%d %b %Y"  # e.g. 30 Aug 2024, 09 Sep 2024


def _parse_date(s: str):
    if not s or not s.strip():
        return None
    try:
        return datetime.strptime(s.strip(), DATE_FMT).date().isoformat()
    except ValueError:
        return None


def _is_numeric(s: str) -> bool:
    if s is None or not str(s).strip():
        return False
    try:
        float(str(s).strip())
        return True
    except ValueError:
        return False


def _is_data_row(row) -> bool:
    if len(row) < 5:
        return False
    if not (row[0] and str(row[0]).strip()):
        return False
    pay_type = str(row[1]).strip() if row[1] else ""
    if pay_type in ("Total Earnings", ""):
        return False
    if not (row[3] and str(row[3]).strip()):
        return False
    if not _is_numeric(row[4]):
        return False
    return True


def read_csv_rows(csv_path: Path):
    """Yield normalized dicts: name, date, pay_item_type, pay_item, units."""
    with open(csv_path, newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.reader(f)
        for row in reader:
            if not _is_data_row(row):
                continue
            parsed_date = _parse_date(row[3])
            if not parsed_date:
                continue
            yield {
                "name": str(row[0]).strip(),
                "date": parsed_date,
                "pay_item_type": str(row[1]).strip(),
                "pay_item": str(row[2]).strip() if row[2] else "",
                "units": float(str(row[4]).strip()),
            }


def main():
    argv = sys.argv[1:]
    out_path = None
    args = []
    i = 0
    while i < len(argv):
        if argv[i] == "--csv-out" and i + 1 < len(argv):
            out_path = Path(argv[i + 1])
            i += 2
            continue
        if not argv[i].startswith("--"):
            args.append(argv[i])
        i += 1
    csv_out = out_path is not None

    if not args:
        print("Usage: python scripts/load_payroll_hrs.py [--csv-out output.csv] <path_to_payroll_activity.csv>")
        sys.exit(1)
    csv_path = Path(args[0])
    if not csv_path.exists():
        print(f"File not found: {csv_path}")
        sys.exit(1)

    rows = list(read_csv_rows(csv_path))
    print(f"Parsed {len(rows)} data rows from {csv_path}")

    if out_path:
        with open(out_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["name", "date", "pay_item_type", "pay_item", "units"])
            w.writeheader()
            w.writerows(rows)
        print(f"Wrote {out_path}")
        return

    if not create_client:
        print("Install supabase: pip install supabase")
        sys.exit(1)
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_ANON_KEY")
    if not url or not key:
        print("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_ANON_KEY), or use --csv-out to write CSV.")
        sys.exit(1)

    client = create_client(url, key)
    inserted = 0
    for i in range(0, len(rows), BATCH_SIZE):
        batch = rows[i : i + BATCH_SIZE]
        client.table("fin_payroll_hrs").insert(batch).execute()
        inserted += len(batch)
        print(f"  Inserted {inserted}/{len(rows)}")
    print("Done.")


if __name__ == "__main__":
    main()
