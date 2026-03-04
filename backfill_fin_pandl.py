#!/usr/bin/env python3
"""
Backfill public.fin_pandl from Scendar Account Transactions Excel files.
Usage:
  python backfill_fin_pandl.py <path_to_GSP.xlsx> <path_to_L2.xlsx>
Requires: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_ANON_KEY) in env.
"""
import os
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

try:
    import openpyxl
except ImportError:
    sys.exit("Install openpyxl: pip install openpyxl")

try:
    from supabase import create_client
except ImportError:
    sys.exit("Install supabase: pip install supabase")

# Default paths (Scendar exports)
DEFAULT_GSP = "/Users/shauntownsend/Downloads/Scendar/Global_Strength_Projects_Pty_Ltd_-_Account_Transactions_-_Shaun.xlsx"
DEFAULT_L2 = "/Users/shauntownsend/Downloads/Scendar/Lockeroom_Two_Pty_Ltd__-_Account_Transactions_-_Shaun.xlsx"

SHEET_NAME = "Account Transactions"
HEADER_ROW_INDEX = 5  # 0-based: row 6 in Excel
GSP_GYM = "bridge"
L2_GYM = "bligh"
BATCH_SIZE = 200

# Payroll type: only for Wages/Salaries accounts, by closest keyword match
WAGES_SALARIES_KEYWORDS = {
    "Coaches": ("coach", "coaches"),
    "Executives": ("exec", "execs", "executive", "executives"),
    "Casuals": ("casual", "casuals"),
}


def _payroll_type_from_wages_or_salaries(account: str) -> str | None:
    """If account includes 'Wages' or 'Salaries', return payroll type by closest keyword match (Coach/Exec/Executive/Casual)."""
    if not account:
        return None
    text = str(account).strip().lower()
    if "wages" not in text and "salaries" not in text:
        return None
    for payroll_type, keywords in WAGES_SALARIES_KEYWORDS.items():
        if any(kw in text for kw in keywords):
            return payroll_type
    return None


def _to_num(v):
    if v is None:
        return 0
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(Decimal(str(v).strip()))
    except Exception:
        return 0.0


def _to_date(v):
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


def _recharge_to_gym(gym, account, description, credit):
    """Set recharge_to_gym when: (1) it's a credit and (2) 'Recharge' in category, description, or name (category)."""
    if gym != GSP_GYM:
        return None
    if not credit or credit <= 0:
        return None
    category_or_name = str(account or "").strip()
    desc = str(description or "").strip()
    if "Recharge" in category_or_name or "Recharge" in desc:
        return L2_GYM
    return None


def _truncate(s, max_len=2000):
    if s is None:
        return None
    s = str(s).strip()
    return s[:max_len] if len(s) > max_len else s or None


def read_sheet(path: str, gym: str, has_gross_gst: bool):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[SHEET_NAME]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    # Data starts after header (row index 5 = 6th row)
    data_rows = rows[HEADER_ROW_INDEX + 1 :]
    out = []
    for r in data_rows:
        account = r[0] if len(r) > 0 else None
        # Skip only if Account is 'Total'
        if account is not None and str(account).strip() == "Total":
            continue
        category = (str(account).strip() if account else "") or "Uncategorised"
        date_val = _to_date(r[1] if len(r) > 1 else None)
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
        rec = {
            "gym": gym,
            "category": category,
            "date": date_val,
            "source": source,
            "description": description,
            "reference": reference,
            "debit": debit,
            "credit": credit,
            "comments": comments,
            "payroll_type": _payroll_type_from_wages_or_salaries(account),
            "recharge_to_gym": _recharge_to_gym(gym, account, description, credit),
        }
        out.append(rec)
    return out


def _escape_sql(s):
    if s is None:
        return "NULL"
    return "'" + str(s).replace("\\", "\\\\").replace("'", "''") + "'"


def _row_to_values(r):
    return f"({_escape_sql(r['gym'])},{_escape_sql(r['category'])},{_escape_sql(r['date'])},{_escape_sql(r['source'])},{_escape_sql(r['description'])},{_escape_sql(r['reference'])},{r['debit']},{r['credit']},{_escape_sql(r['comments'])},{_escape_sql(r['payroll_type'])},{_escape_sql(r['recharge_to_gym'])})"


def write_sql_chunks(all_rows: list, out_dir: str):
    os.makedirs(out_dir, exist_ok=True)
    cols = "gym,category,date,source,description,reference,debit,credit,comments,payroll_type,recharge_to_gym"
    for i in range(0, len(all_rows), BATCH_SIZE):
        batch = all_rows[i : i + BATCH_SIZE]
        values = ",\n".join(_row_to_values(r) for r in batch)
        sql = f"INSERT INTO public.fin_pandl ({cols})\nVALUES\n{values};"
        path = os.path.join(out_dir, f"chunk_{i // BATCH_SIZE:04d}.sql")
        with open(path, "w") as f:
            f.write(sql)
        print(f"  Wrote {path}")


def main():
    out_sql_dir = None
    file_args = []
    for a in sys.argv[1:]:
        if a.startswith("--sql-dir="):
            out_sql_dir = a.split("=", 1)[1]
        else:
            file_args.append(a)
    gsp_path = file_args[0] if len(file_args) > 0 else DEFAULT_GSP
    l2_path = file_args[1] if len(file_args) > 1 else DEFAULT_L2

    for p in (gsp_path, l2_path):
        if not Path(p).exists():
            print(f"File not found: {p}")
            sys.exit(1)

    print("Reading GSP...")
    rows_gsp = read_sheet(gsp_path, GSP_GYM, has_gross_gst=False)
    print(f"  {len(rows_gsp)} rows")
    print("Reading L2...")
    rows_l2 = read_sheet(l2_path, L2_GYM, has_gross_gst=True)
    print(f"  {len(rows_l2)} rows")

    all_rows = rows_gsp + rows_l2
    print(f"Total rows: {len(all_rows)}")

    if out_sql_dir:
        print(f"Writing SQL chunks to {out_sql_dir}...")
        write_sql_chunks(all_rows, out_sql_dir)
        print("Done. Run the chunk SQL files against Supabase (e.g. via MCP or psql).")
        return

    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_ANON_KEY")
    if not url or not key:
        print("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_ANON_KEY), or use --sql-dir=DIR to write SQL chunks.")
        sys.exit(1)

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
