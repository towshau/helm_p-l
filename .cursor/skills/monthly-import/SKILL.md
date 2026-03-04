---
name: monthly-import
description: Process monthly Scendar payroll hours or accounting statement uploads into Supabase. Use when the user mentions uploading payroll, account transactions, reconciled statements, or monthly P&L data.
---

# Monthly Data Import

Repository: `https://github.com/towshau/helm_p-l`

Handles two import types: **payroll hours** and **accounting (P&L) transactions**.

## Step 0 -- Ensure the Repo is Available

The loader scripts live in the `helm_p-l` repo. Before running anything:

1. Check if the repo is already cloned locally:
   ```bash
   HELM_DIR="$HOME/helm_p-l"
   if [ ! -d "$HELM_DIR" ]; then
     git clone https://github.com/towshau/helm_p-l.git "$HELM_DIR"
   else
     cd "$HELM_DIR" && git pull
   fi
   ```

2. Install dependencies (if not already done):
   ```bash
   cd "$HELM_DIR" && pip install -r requirements.txt
   ```

3. Verify environment variables are set:
   - `SUPABASE_URL` -- the Supabase project URL
   - `SUPABASE_SERVICE_ROLE_KEY` -- the service role key (not anon key)

   If not set, prompt the user to export them or create a `.env` file.

All script paths below are relative to `$HELM_DIR`.

## Step 1 -- Identify the Import Type

Examine the file(s) the user provides:

**Payroll hours** (CSV):
- Columns: Employee, Pay Item Type, Pay Item, Date, Units
- User says "payroll" / "payroll hours"
- Script: `scripts/load_payroll_hrs.py`
- Target table: `fin_payroll_hrs`

**Accounting / P&L** (Excel or CSV):
- Excel (.xlsx): Scendar "Account Transactions" workbook, one per entity
- CSV (.csv): per-category files with side-by-side GSP/L2 layout
- User says "account transactions" / "reconciled statement" / "P&L"
- Script: `scripts/load_fin_pandl.py`
- Target table: `fin_pandl`

## Step 2 -- Determine the Month

Extract the month from:
- Excel: row 3 contains "For the period {start} to {end}"
- CSV filename: e.g. "January 2026 - Account Transactions - ..."
- Payroll: scan the date column
- Or ask the user

## Step 3 -- Dedup Check (Supabase MCP)

Before inserting, check for existing data using `execute_sql` via the Supabase MCP.

For payroll:
```sql
SELECT count(*) AS cnt FROM fin_payroll_hrs
WHERE date >= 'YYYY-MM-01' AND date < 'YYYY-MM+1-01';
```

For accounting:
```sql
SELECT count(*) AS cnt FROM fin_pandl
WHERE date >= 'YYYY-MM-01' AND date < 'YYYY-MM+1-01';
```

If count > 0, warn the user:
> "There are already {cnt} rows in {table} for {Month YYYY}. Proceeding will add duplicates. Continue or abort?"

Only proceed if the user confirms.

## Step 4 -- Run the Loader

Run from the repo directory (`$HELM_DIR`).

**Payroll:**
```bash
cd "$HELM_DIR" && python scripts/load_payroll_hrs.py <path_to_csv>
```

**Accounting (Excel -- primary):**
```bash
cd "$HELM_DIR" && python scripts/load_fin_pandl.py <gsp.xlsx> <l2.xlsx> [l3.xlsx]
```
Files can be in any order; entity is auto-detected from workbook header.

**Accounting (CSV -- fallback):**
```bash
cd "$HELM_DIR" && python scripts/load_fin_pandl.py <directory_of_csvs/>
# or
cd "$HELM_DIR" && python scripts/load_fin_pandl.py <file1.csv> <file2.csv> ...
```
Category is extracted from filename. Files ending in `_stacked` are auto-skipped.

**Dry run** (parse only, no insert):
```bash
cd "$HELM_DIR" && python scripts/load_fin_pandl.py --dry-run <files...>
```

## Step 5 -- Report Results

After the script completes, summarise:
- Number of rows parsed per entity/gym
- Number of rows inserted
- Any warnings (skipped rows, missing dates)

## Entity / Gym Mapping

| Entity | Gym Label |
|--------|-----------|
| Global Strength Projects | bridge |
| Lockeroom Two | bligh |
| Lockeroom Three | collins |

## Environment Requirements

- Python 3.10+
- `pip install -r requirements.txt` (openpyxl, supabase)
- Environment variables: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`

## Supabase Table Schemas

**fin_payroll_hrs**: id, name, date, pay_item_type, pay_item, units, created_at, coach_id, exec_status

**fin_pandl**: id, gym, category, date, source, description, reference, debit, credit, comments, created_at, payroll_type, recharge_to_gym
