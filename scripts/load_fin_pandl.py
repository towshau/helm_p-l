#!/usr/bin/env python3
"""
Load monthly Scendar Account Transactions into public.fin_pandl.

Supports:
  - Excel workbooks (.xlsx): one per entity, auto-detected from header row.
  - CSV files (.csv): one per category (side-by-side GSP/L2 layout).
  - CSV directory: batch-process all .csv files in a folder.

Usage:
  python scripts/load_fin_pandl.py <file1.xlsx> [file2.xlsx] [file3.xlsx]
  python scripts/load_fin_pandl.py <file.csv> [file2.csv ...]
  python scripts/load_fin_pandl.py <directory_of_csvs/>
  python scripts/load_fin_pandl.py --dry-run <files...>
  python scripts/load_fin_pandl.py --csv-out combined.csv <files...>

Requires: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY env vars for insert mode.
"""
import csv
import os
import re
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

try:
    import openpyxl
except ImportError:
    openpyxl = None

try:
    from supabase import create_client
except ImportError:
    create_client = None

# ── Entity → gym mapping ─────────────────────────────────────────────────────

ENTITY_GYM_MAP = {
    "global strength projects": "bridge",
    "lockeroom two": "bligh",
    "lockeroom three": "collins",
}

BATCH_SIZE = 200
EXCEL_SHEET = "Account Transactions"
EXCEL_DATA_START = 5  # 0-based row index where data begins (after header block)

WAGES_SALARIES_KEYWORDS = {
    "Coaches": ("coach", "coaches"),
    "Executives": ("exec", "execs", "executive", "executives"),
    "Casuals": ("casual", "casuals"),
}

CSV_DATE_FMT = "%d %b %Y"

# ── Shared helpers ────────────────────────────────────────────────────────────


def _detect_gym(entity_text: str) -> str | None:
    """Match entity header text to a gym label."""
    text = str(entity_text).strip().lower()
    for key, gym in ENTITY_GYM_MAP.items():
        if key in text:
            return gym
    return None


def _payroll_type(account: str) -> str | None:
    if not account:
        return None
    text = str(account).strip().lower()
    if "wages" not in text and "salaries" not in text:
        return None
    for ptype, keywords in WAGES_SALARIES_KEYWORDS.items():
        if any(kw in text for kw in keywords):
            return ptype
    return None


def _recharge_to_gym(gym: str, category: str, description: str, credit: float) -> str | None:
    if gym != "bridge":
        return None
    if not credit or credit <= 0:
        return None
    cat = str(category or "").strip()
    desc = str(description or "").strip()
    if "Recharge" in cat or "Recharge" in desc:
        return "bligh"
    return None


def _to_num(v) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "")
    if not s or s.upper() == "AUD":
        return 0.0
    try:
        return float(Decimal(s))
    except (InvalidOperation, ValueError):
        return 0.0


def _to_date_excel(v) -> str | None:
    if v is None:
        return None
    if hasattr(v, "date"):
        return v.date().isoformat()
    if isinstance(v, str):
        try:
            return datetime.fromisoformat(v.replace("Z", "+00:00")).date().isoformat()
        except Exception:
            pass
    return None


def _to_date_csv(s: str) -> str | None:
    if not s or not s.strip():
        return None
    try:
        return datetime.strptime(s.strip(), CSV_DATE_FMT).date().isoformat()
    except ValueError:
        return None


def _truncate(s, max_len=2000) -> str | None:
    if s is None:
        return None
    s = str(s).strip()
    return s[:max_len] if len(s) > max_len else (s or None)


# ── Excel reader ──────────────────────────────────────────────────────────────


def read_excel(path: str) -> list[dict]:
    """Read a Scendar Account Transactions workbook. Auto-detects entity/gym."""
    if openpyxl is None:
        sys.exit("Install openpyxl: pip install openpyxl")

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[EXCEL_SHEET]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    if len(rows) < EXCEL_DATA_START + 1:
        print(f"  WARNING: {path} has too few rows, skipping")
        return []

    entity_row = str(rows[1][0] or "").strip()
    gym = _detect_gym(entity_row)
    if not gym:
        sys.exit(f"Cannot detect entity from row 2 of {path}: '{entity_row}'")

    has_gross_gst = gym != "bridge"

    out = []
    for r in rows[EXCEL_DATA_START:]:
        account = r[0] if len(r) > 0 else None
        if account is not None and str(account).strip() == "Total":
            continue
        if account is None or not str(account).strip():
            continue

        category = str(account).strip()
        date_val = _to_date_excel(r[1] if len(r) > 1 else None)
        source = _truncate(r[2], 500) if len(r) > 2 else None
        description = _truncate(r[4], 2000) if len(r) > 4 else None
        reference = _truncate(r[5], 500) if len(r) > 5 else None
        debit = _to_num(r[6] if len(r) > 6 else None)
        credit = _to_num(r[7] if len(r) > 7 else None)

        comments = None
        if has_gross_gst and len(r) > 9:
            g, gst = r[8], r[9]
            if g is not None or gst is not None:
                comments = f"Gross: {g}; GST: {gst}"

        out.append({
            "gym": gym,
            "category": category,
            "date": date_val,
            "source": source,
            "description": description,
            "reference": reference,
            "debit": debit,
            "credit": credit,
            "comments": comments,
            "payroll_type": _payroll_type(category),
            "recharge_to_gym": _recharge_to_gym(gym, category, description, credit),
        })
    return out


# ── CSV reader ────────────────────────────────────────────────────────────────

_CATEGORY_RE = re.compile(
    r"Account Transactions\s*-\s*(.+?)(?:_stacked)?\.csv$", re.IGNORECASE
)


def _extract_category_from_filename(path: str) -> str:
    m = _CATEGORY_RE.search(Path(path).name)
    return m.group(1).strip() if m else Path(path).stem


def read_csv_file(path: str) -> list[dict]:
    """Read a single Scendar per-category CSV (side-by-side GSP/L2 layout)."""
    category = _extract_category_from_filename(path)
    all_rows: list[list[str]] = []

    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.reader(f)
        for row in reader:
            all_rows.append(row)

    if len(all_rows) < 8:
        print(f"  WARNING: {path} has too few rows, skipping")
        return []

    # Detect gyms from row 2 (entity names)
    entity_row = all_rows[1] if len(all_rows) > 1 else []
    left_gym = _detect_gym(entity_row[0]) if len(entity_row) > 0 else None
    right_entity = ""
    for cell in entity_row[8:]:
        if cell and cell.strip():
            right_entity = cell
            break
    right_gym = _detect_gym(right_entity) if right_entity else None

    out = []
    for row in all_rows[7:]:
        if not row:
            continue

        left_date_str = row[0].strip() if len(row) > 0 and row[0] else ""
        if left_date_str.startswith("Total"):
            left_date_str = ""

        if left_gym and left_date_str:
            date_val = _to_date_csv(left_date_str)
            if date_val:
                source = _truncate(row[1], 500) if len(row) > 1 else None
                description = _truncate(row[2], 2000) if len(row) > 2 else None
                reference = _truncate(row[3], 500) if len(row) > 3 else None
                debit = _to_num(row[4]) if len(row) > 4 else 0.0
                credit = _to_num(row[5]) if len(row) > 5 else 0.0

                out.append({
                    "gym": left_gym,
                    "category": category,
                    "date": date_val,
                    "source": source,
                    "description": description,
                    "reference": reference,
                    "debit": debit,
                    "credit": credit,
                    "comments": None,
                    "payroll_type": _payroll_type(category),
                    "recharge_to_gym": _recharge_to_gym(left_gym, category, description, credit),
                })

        right_date_str = ""
        if len(row) > 9 and row[9]:
            right_date_str = row[9].strip()
        if right_date_str.startswith("Total"):
            right_date_str = ""

        if right_gym and right_date_str:
            date_val = _to_date_csv(right_date_str)
            if date_val:
                source = _truncate(row[10], 500) if len(row) > 10 else None
                description = _truncate(row[11], 2000) if len(row) > 11 else None
                reference = _truncate(row[12], 500) if len(row) > 12 else None
                debit = _to_num(row[13]) if len(row) > 13 else 0.0
                credit = _to_num(row[14]) if len(row) > 14 else 0.0

                out.append({
                    "gym": right_gym,
                    "category": category,
                    "date": date_val,
                    "source": source,
                    "description": description,
                    "reference": reference,
                    "debit": debit,
                    "credit": credit,
                    "comments": None,
                    "payroll_type": _payroll_type(category),
                    "recharge_to_gym": _recharge_to_gym(right_gym, category, description, credit),
                })

    return out


# ── Main ──────────────────────────────────────────────────────────────────────


def _resolve_inputs(raw_args: list[str]) -> list[Path]:
    """Expand directories to their .csv contents; return list of file paths."""
    files = []
    for arg in raw_args:
        p = Path(arg)
        if p.is_dir():
            for child in sorted(p.iterdir()):
                if child.suffix.lower() in (".csv", ".xlsx") and "_stacked" not in child.name:
                    files.append(child)
        elif p.is_file():
            files.append(p)
        else:
            print(f"WARNING: path not found, skipping: {p}")
    return files


def main():
    argv = sys.argv[1:]
    dry_run = False
    csv_out_path = None
    raw_args = []
    i = 0
    while i < len(argv):
        if argv[i] == "--dry-run":
            dry_run = True
            i += 1
        elif argv[i] == "--csv-out" and i + 1 < len(argv):
            csv_out_path = Path(argv[i + 1])
            i += 2
        elif not argv[i].startswith("--"):
            raw_args.append(argv[i])
            i += 1
        else:
            i += 1

    if not raw_args:
        print("Usage: python scripts/load_fin_pandl.py [--dry-run] [--csv-out FILE] <files_or_dirs...>")
        print()
        print("Examples:")
        print("  python scripts/load_fin_pandl.py gsp_jan.xlsx l2_jan.xlsx")
        print("  python scripts/load_fin_pandl.py ~/Downloads/jan-csvs/")
        print("  python scripts/load_fin_pandl.py --dry-run gsp.xlsx")
        sys.exit(1)

    files = _resolve_inputs(raw_args)
    if not files:
        print("No .xlsx or .csv files found in the provided paths.")
        sys.exit(1)

    all_rows = []
    for f in files:
        print(f"Reading {f.name} ...")
        if f.suffix.lower() == ".xlsx":
            rows = read_excel(str(f))
        elif f.suffix.lower() == ".csv":
            rows = read_csv_file(str(f))
        else:
            print(f"  Skipping unsupported format: {f.suffix}")
            continue
        print(f"  {len(rows)} rows")
        all_rows.extend(rows)

    print(f"\nTotal: {len(all_rows)} rows from {len(files)} file(s)")

    if dry_run:
        gyms = {}
        for r in all_rows:
            gyms[r["gym"]] = gyms.get(r["gym"], 0) + 1
        for g, c in sorted(gyms.items()):
            print(f"  {g}: {c} rows")
        print("Dry run complete -- no data written.")
        return

    if csv_out_path:
        fields = ["gym", "category", "date", "source", "description",
                   "reference", "debit", "credit", "comments",
                   "payroll_type", "recharge_to_gym"]
        with open(csv_out_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(all_rows)
        print(f"Wrote {csv_out_path}")
        return

    if create_client is None:
        sys.exit("Install supabase: pip install supabase")
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_ANON_KEY")
    if not url or not key:
        sys.exit("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY, or use --csv-out / --dry-run.")

    client = create_client(url, key)
    inserted = 0
    for i in range(0, len(all_rows), BATCH_SIZE):
        batch = all_rows[i : i + BATCH_SIZE]
        client.table("fin_pandl").insert(batch).execute()
        inserted += len(batch)
        print(f"  Inserted {inserted}/{len(all_rows)}")
    print("Done.")


if __name__ == "__main__":
    main()
