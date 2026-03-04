#!/usr/bin/env python3
"""
Populate staging table hubspot_created_reco from Closed Won Excel for created_at backfill review.

Usage:
  python scripts/backfill_member_memberships_created_at.py [path_to_Closed_Won_Members.xlsx]

Requires:
  - SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_ANON_KEY) in env.
  - Run sql/hubspot_created_reco.sql in Supabase first to create the table.

Options:
  --truncate    Truncate hubspot_created_reco before inserting (default: append).
  --dry-run     Only print match stats and sample rows; do not insert.
  --csv FILE    Write staging rows to CSV file instead of inserting (for manual upload to Supabase).
                Example: --csv hubspot_created_reco.csv
  --members-json FILE     Load members from JSON export (e.g. from MCP/Supabase); use with --memberships-json to skip Supabase.
  --memberships-json FILE Load member_memberships from JSON export; use with --members-json to skip Supabase.
"""

import os
import re
import sys
import csv
import json
from datetime import datetime
from pathlib import Path

# Optional: load .env if present (pip install python-dotenv)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    import openpyxl
except ImportError:
    sys.exit("Install openpyxl: pip install openpyxl")

try:
    from supabase import create_client
except ImportError:
    sys.exit("Install supabase: pip install supabase")

try:
    from rapidfuzz import fuzz
except ImportError:
    sys.exit("Install rapidfuzz: pip install rapidfuzz")

# Excel
DEFAULT_EXCEL = "/Users/shauntownsend/Downloads/Closed_Won_Members.xlsx"
SHEET_NAME = "Closed Won Contacts"
HEADER_ROW_INDEX = 3  # 0-based: row 4 in Excel
COL_FULL_NAME = 0
COL_EMAIL = 1
COL_PHONE = 2
COL_DATE_CLOSED = 3

# Supabase table/column names (override via env if needed)
MEMBERS_TABLE = os.environ.get("MEMBERS_TABLE", "member_database")
MEMBER_MEMBERSHIPS_TABLE = "member_memberships"
STAGING_TABLE = "hubspot_created_reco"

# Name columns on members: "first_name,last_name" or "member_name" (member_database has member_name)
MEMBERS_NAME_COLUMNS = os.environ.get("MEMBERS_NAME_COLUMNS", "member_name,first_name,last_name").strip().split(",")

FUZZ_THRESHOLD = 90  # minimum ratio for fuzzy name match (0-100)
BATCH_SIZE = 100
TIMEZONE = "Australia/Sydney"


def _normalize_name(s: str | None) -> str:
    if s is None:
        return ""
    return " ".join(str(s).strip().lower().split())


def _normalize_email(s: str | None) -> str:
    if s is None:
        return ""
    return str(s).strip().lower()


def _normalize_phone(s: str | None) -> str:
    if s is None:
        return ""
    return re.sub(r"\D", "", str(s).strip())


def _normalize_members_list(rows: list[dict]) -> list[dict]:
    """Convert API/JSON member rows to {id, name, email, phone} for matching."""
    out = []
    for row in rows:
        id_ = row.get("id")
        if id_ is None:
            continue
        if row.get("member_name"):
            name = str(row["member_name"]).strip()
        elif row.get("full_name"):
            name = str(row["full_name"]).strip()
        else:
            first = str(row.get("first_name") or "").strip()
            last = str(row.get("last_name") or "").strip()
            name = " ".join([first, last]).strip() or (first or last)
        phone_val = row.get("phone")
        if phone_val is not None and not isinstance(phone_val, str):
            phone_val = str(int(phone_val))
        out.append({
            "id": id_,
            "name": name,
            "email": _normalize_email(row.get("email")),
            "phone": _normalize_phone(phone_val),
        })
    return out


def _parse_date_closed(val) -> str | None:
    """Parse Excel date (dd/mm/yyyy or datetime) to ISO date string."""
    if val is None:
        return None
    if hasattr(val, "date"):
        return val.date().isoformat()
    if isinstance(val, str):
        val = val.strip()
        for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(val, fmt).date().isoformat()
            except ValueError:
                continue
    return None


def _to_timestamptz(iso_date: str | None) -> str | None:
    """Return ISO timestamptz for start of day in TIMEZONE."""
    if not iso_date:
        return None
    try:
        dt = datetime.fromisoformat(iso_date + "T00:00:00")
        # Assume local time is Australia/Sydney for backfill
        return dt.isoformat() + "+10:00"
    except Exception:
        return None


def _format_timestamp_for_csv(val) -> str:
    """Format timestamp for Supabase CSV import: YYYY-MM-DD HH:mm:ss (no T, no timezone, no microseconds)."""
    if val is None:
        return ""
    s = str(val).strip()
    if not s:
        return ""
    try:
        # Handle ISO with T or space, optional microseconds, optional timezone
        s_clean = s.replace("T", " ").split("+")[0].split("Z")[0].strip()
        if "." in s_clean:
            s_clean = s_clean.split(".")[0]
        if len(s_clean) >= 19:
            return s_clean[:19]  # YYYY-MM-DD HH:mm:ss
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return s[:19] if len(s) >= 19 else s


def read_excel(path: str) -> list[dict]:
    """Read Closed Won Contacts sheet; return list of dicts with full_name, email, phone, date_closed."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[SHEET_NAME]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    data_rows = rows[HEADER_ROW_INDEX + 1 :]
    out = []
    for r in data_rows:
        full_name = (r[COL_FULL_NAME] if len(r) > COL_FULL_NAME else None) or ""
        if not str(full_name).strip():
            continue
        email = r[COL_EMAIL] if len(r) > COL_EMAIL else None
        phone = r[COL_PHONE] if len(r) > COL_PHONE else None
        date_closed = _parse_date_closed(r[COL_DATE_CLOSED] if len(r) > COL_DATE_CLOSED else None)
        if not date_closed:
            continue
        out.append({
            "full_name": str(full_name).strip(),
            "email": email,
            "phone": phone,
            "date_closed": date_closed,
        })
    return out


def fetch_members(client) -> list[dict]:
    """Fetch all members with id and name/email/phone for matching."""
    cols = ["id"]
    if "full_name" in MEMBERS_NAME_COLUMNS:
        cols.append("full_name")
    elif "member_name" in MEMBERS_NAME_COLUMNS:
        cols.append("member_name")
    if "first_name" in MEMBERS_NAME_COLUMNS or any("first_name" in c for c in MEMBERS_NAME_COLUMNS):
        cols.append("first_name")
    if "last_name" in MEMBERS_NAME_COLUMNS or any("last_name" in c for c in MEMBERS_NAME_COLUMNS):
        cols.append("last_name")
    if "first_name" not in cols and "last_name" not in cols and "full_name" not in cols and "member_name" not in cols:
        cols.extend(["first_name", "last_name"])
    cols.extend(["email", "phone"])
    cols = list(dict.fromkeys(cols))
    try:
        r = client.table(MEMBERS_TABLE).select(",".join(cols)).execute()
    except Exception as e:
        print(f"Error fetching members: {e}", file=sys.stderr)
        raise
    return _normalize_members_list(r.data or [])


def fetch_memberships(client) -> list[dict]:
    """Fetch member_memberships with id, member_id, start_date, end_date, created_at."""
    try:
        r = client.table(MEMBER_MEMBERSHIPS_TABLE).select(
            "id,member_id,start_date,end_date,created_at"
        ).execute()
    except Exception as e:
        print(f"Error fetching member_memberships: {e}", file=sys.stderr)
        raise
    return r.data or []


def load_members_from_json(path: str) -> list[dict]:
    """Load members from a JSON file (e.g. export from member_database). Expects id, member_name or first_name+last_name, email, phone."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return _normalize_members_list(data)


def load_memberships_from_json(path: str) -> list[dict]:
    """Load member_memberships from a JSON file. Expects id, member_id, start_date, end_date, created_at."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def first_membership_per_member(memberships: list[dict]) -> dict:
    """Return map member_id -> first membership row (by created_at then start_date)."""
    by_member = {}
    for m in memberships:
        mid = m.get("member_id")
        if mid is None:
            continue
        created = m.get("created_at") or ""
        start = m.get("start_date") or ""
        key = (created, start, str(m.get("id", "")))
        if mid not in by_member or key < by_member[mid]["_sort_key"]:
            by_member[mid] = {**m, "_sort_key": key}
    return {mid: {k: v for k, v in m.items() if k != "_sort_key"} for mid, m in by_member.items()}


def match_excel_to_members(
    excel_rows: list[dict], members: list[dict]
) -> list[tuple[dict, dict, str]]:
    """
    For each Excel row, find best matching member. Return list of (excel_row, member, match_strategy).
    Strategies: exact_name, fuzzy_name, email, phone.
    """
    name_norm_to_members = {}
    for mem in members:
        n = _normalize_name(mem["name"])
        if n:
            name_norm_to_members.setdefault(n, []).append(mem)
    email_to_members = {}
    for mem in members:
        e = mem["email"]
        if e:
            email_to_members.setdefault(e, []).append(mem)
    phone_to_members = {}
    for mem in members:
        p = mem["phone"]
        if p:
            phone_to_members.setdefault(p, []).append(mem)

    member_list = list(members)
    used_member_ids = set()

    results = []
    for row in excel_rows:
        name_norm = _normalize_name(row["full_name"])
        email_norm = _normalize_email(row["email"])
        phone_norm = _normalize_phone(row["phone"])

        chosen = None
        strategy = None

        # 1) Exact name
        if name_norm and name_norm in name_norm_to_members:
            cands = [m for m in name_norm_to_members[name_norm] if m["id"] not in used_member_ids]
            if cands:
                chosen = cands[0]
                strategy = "exact_name"

        # 2) Fuzzy name
        if chosen is None and name_norm and member_list:
            best_ratio = FUZZ_THRESHOLD - 1
            for m in member_list:
                if m["id"] in used_member_ids:
                    continue
                ratio = fuzz.ratio(name_norm, _normalize_name(m["name"]))
                if ratio >= FUZZ_THRESHOLD and ratio > best_ratio:
                    best_ratio = ratio
                    chosen = m
                    strategy = "fuzzy_name"

        # 3) Email
        if chosen is None and email_norm and email_norm in email_to_members:
            cands = [m for m in email_to_members[email_norm] if m["id"] not in used_member_ids]
            if cands:
                chosen = cands[0]
                strategy = "email"

        # 4) Phone
        if chosen is None and phone_norm and phone_norm in phone_to_members:
            cands = [m for m in phone_to_members[phone_norm] if m["id"] not in used_member_ids]
            if cands:
                chosen = cands[0]
                strategy = "phone"

        if chosen is not None:
            used_member_ids.add(chosen["id"])
            results.append((row, chosen, strategy))
        else:
            results.append((row, None, "unmatched"))

    return results


def build_staging_rows(
    matches: list[tuple[dict, dict, str]],
    first_membership: dict,
) -> list[dict]:
    """Build rows for hubspot_created_reco. Unmatched or missing first membership are skipped."""
    out = []
    for excel_row, member, strategy in matches:
        if member is None or strategy == "unmatched":
            continue
        mid = member["id"]
        first = first_membership.get(mid)
        if not first:
            continue
        new_created = _to_timestamptz(excel_row["date_closed"])
        if not new_created:
            continue
        out.append({
            "member_id": mid,
            "name_sheet": excel_row["full_name"],
            "name_member_db": member["name"] or None,
            "membership_id": first["id"],
            "start_date": first.get("start_date"),
            "end_date": first.get("end_date"),
            "old_created": first.get("created_at"),
            "new_created": new_created,
            "match_strategy": strategy,
        })
    return out


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Populate hubspot_created_reco from Closed Won Excel")
    parser.add_argument("excel_path", nargs="?", default=DEFAULT_EXCEL, help="Path to Closed_Won_Members.xlsx")
    parser.add_argument("--truncate", action="store_true", help="Truncate staging table before insert")
    parser.add_argument("--dry-run", action="store_true", help="Do not insert; print stats and sample")
    parser.add_argument("--csv", metavar="FILE", default=None, help="Write staging rows to CSV for manual upload")
    parser.add_argument("--members-json", metavar="FILE", default=None, help="Load members from JSON (skip Supabase)")
    parser.add_argument("--memberships-json", metavar="FILE", default=None, help="Load memberships from JSON (skip Supabase)")
    args = parser.parse_args()

    excel_path = Path(args.excel_path)
    if not excel_path.exists():
        print(f"File not found: {excel_path}", file=sys.stderr)
        sys.exit(1)

    use_json = args.members_json and args.memberships_json
    if use_json:
        if not Path(args.members_json).exists():
            print(f"File not found: {args.members_json}", file=sys.stderr)
            sys.exit(1)
        if not Path(args.memberships_json).exists():
            print(f"File not found: {args.memberships_json}", file=sys.stderr)
            sys.exit(1)
        if not args.csv:
            print("When using --members-json and --memberships-json you must specify --csv to write output.", file=sys.stderr)
            sys.exit(1)

    if not use_json:
        url = os.environ.get("SUPABASE_URL")
        key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ.get("SUPABASE_ANON_KEY")
        if not url or not key:
            print("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_ANON_KEY), or use --members-json and --memberships-json.", file=sys.stderr)
            sys.exit(1)

    print("Reading Excel...")
    excel_rows = read_excel(str(excel_path))
    print(f"  {len(excel_rows)} rows")

    if use_json:
        print("Loading members from JSON...")
        members = load_members_from_json(args.members_json)
        print(f"  {len(members)} members")
        print("Loading member_memberships from JSON...")
        memberships = load_memberships_from_json(args.memberships_json)
        print(f"  {len(memberships)} rows")
    else:
        client = create_client(url, key)
        print("Fetching members...")
        members = fetch_members(client)
        print(f"  {len(members)} members")
        print("Fetching member_memberships...")
        memberships = fetch_memberships(client)
        print(f"  {len(memberships)} rows")

    first_membership = first_membership_per_member(memberships)
    print(f"  {len(first_membership)} members with at least one membership")

    print("Matching Excel -> members...")
    matches = match_excel_to_members(excel_rows, members)
    by_strategy = {}
    for _, _, s in matches:
        by_strategy[s] = by_strategy.get(s, 0) + 1
    for s, count in sorted(by_strategy.items(), key=lambda x: -x[1]):
        print(f"  {s}: {count}")
    unmatched = by_strategy.get("unmatched", 0)
    if unmatched:
        print(f"  (Unmatched rows will be skipped: {unmatched})")

    staging_rows = build_staging_rows(matches, first_membership)
    print(f"Staging rows to insert: {len(staging_rows)}")

    if args.csv is not None:
        csv_path = Path(args.csv)
        if not staging_rows:
            print("No rows to write. CSV not created.")
            return
        fieldnames = ["member_id", "name_sheet", "name_member_db", "membership_id", "start_date", "end_date", "old_created", "new_created", "match_strategy"]
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            w.writeheader()
            for row in staging_rows:
                out = {k: ("" if v is None else str(v)) for k, v in row.items()}
                out["old_created"] = _format_timestamp_for_csv(row.get("old_created"))
                out["new_created"] = _format_timestamp_for_csv(row.get("new_created"))
                w.writerow(out)
        print(f"Wrote {len(staging_rows)} rows to {csv_path.absolute()}")
        print("Upload this CSV to Supabase (Table Editor -> hubspot_created_reco -> Import).")
        return

    if args.dry_run:
        for i, row in enumerate(staging_rows[:5]):
            print(f"  Sample {i+1}: member_id={row['member_id']} name_sheet={row['name_sheet']!r} match_strategy={row['match_strategy']}")
        if len(staging_rows) > 5:
            print("  ...")
        print("Dry run done. No rows inserted.")
        return

    if not staging_rows:
        print("No rows to insert.")
        return

    if args.truncate:
        print("Truncating hubspot_created_reco...")
        try:
            client.table(STAGING_TABLE).delete().neq("id", 0).execute()
        except Exception as e:
            print(f"Truncate failed (table may use RLS or need SQL TRUNCATE): {e}", file=sys.stderr)
            print("Run in Supabase: TRUNCATE public.hubspot_created_reco;", file=sys.stderr)
            sys.exit(1)

    print("Inserting into hubspot_created_reco...")
    inserted = 0
    for i in range(0, len(staging_rows), BATCH_SIZE):
        batch = staging_rows[i : i + BATCH_SIZE]
        client.table(STAGING_TABLE).insert(batch).execute()
        inserted += len(batch)
        print(f"  {inserted}/{len(staging_rows)}")
    print("Done. Staging table hubspot_created_reco is ready for review.")


if __name__ == "__main__":
    main()
