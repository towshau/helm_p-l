# Helm P&L -- Monthly Import SOP

Standard operating procedure for importing monthly payroll hours and accounting transactions from Scendar into Supabase.

---

## Prerequisites

### 1. Python Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Environment Variables

Create a `.env` file (never committed) or export directly:

```bash
export SUPABASE_URL="https://your-project.supabase.co"
export SUPABASE_SERVICE_ROLE_KEY="your-service-role-key"
```

You need the **service role key** (not the anon key) to bypass RLS for bulk inserts.

### 3. Supabase Tables

The scripts insert into two tables in the `public` schema:

| Table | Purpose |
|-------|---------|
| `fin_payroll_hrs` | Employee payroll hours from Scendar payroll exports |
| `fin_pandl` | P&L account transactions from Scendar accounting exports |

---

## Monthly Import: Payroll Hours

### What You Receive

A CSV export from Scendar's Payroll Activity Details report. Format:

```
Employee,Pay Item Type,Pay Item,Date,Units
Aaron James Kidd,Earnings,Ordinary Hours - Casual,30 Aug 2024,1.0
```

### Steps

1. **Download** the payroll CSV from Scendar for the target month.

2. **Check for duplicates** -- before importing, verify the month hasn't already been loaded:

   ```sql
   SELECT count(*) FROM fin_payroll_hrs
   WHERE date >= '2026-02-01' AND date < '2026-03-01';
   ```

   Run this via the Supabase SQL editor or MCP. If count > 0, the month is already loaded.

3. **Run the loader:**

   ```bash
   python scripts/load_payroll_hrs.py ~/Downloads/payroll_feb_2026.csv
   ```

4. **Verify** the insert count matches expectations (typically 50-150 rows per month).

### Dry Run / CSV Output

To inspect without inserting:

```bash
python scripts/load_payroll_hrs.py --csv-out /tmp/preview.csv ~/Downloads/payroll_feb_2026.csv
```

---

## Monthly Import: Account Transactions (P&L)

### What You Receive

Excel workbooks from Scendar -- one per entity:

| File | Entity | Gym |
|------|--------|-----|
| `Global_Strength_Projects_..._Account_Transactions.xlsx` | Global Strength Projects | bridge |
| `Lockeroom_Two_..._Account_Transactions.xlsx` | Lockeroom Two | bligh |
| `Lockeroom_Three_..._Account_Transactions.xlsx` | Lockeroom Three | collins |

Each workbook contains a single "Account Transactions" sheet with columns:
- Account (category), Date, Source, Contact, Description, Reference, Debit, Credit
- L2/L3 also include Gross and GST columns

### Steps

1. **Download** the monthly Excel workbook(s) from Scendar.

2. **Check for duplicates:**

   ```sql
   SELECT count(*) FROM fin_pandl
   WHERE date >= '2026-02-01' AND date < '2026-03-01';
   ```

3. **Run the loader** (pass 1-3 files in any order -- entity is auto-detected):

   ```bash
   python scripts/load_fin_pandl.py \
     ~/Downloads/Scendar/GSP_Account_Transactions_Feb2026.xlsx \
     ~/Downloads/Scendar/L2_Account_Transactions_Feb2026.xlsx
   ```

4. **Verify** the output:
   - GSP (bridge) typically has 500-800 rows per month
   - L2 (bligh) typically has 40-80 rows per month

### Alternative: CSV Files

If you have individual per-category CSV downloads instead of Excel workbooks:

```bash
# Point at a directory of CSVs
python scripts/load_fin_pandl.py ~/Downloads/feb-2026-accounting/

# Or list specific files
python scripts/load_fin_pandl.py \
  "January 2026 - Account Transactions - Advertising.csv" \
  "January 2026 - Account Transactions - Rent.csv"
```

Files ending in `_stacked` are automatically skipped.

### Dry Run

```bash
python scripts/load_fin_pandl.py --dry-run ~/Downloads/Scendar/GSP.xlsx ~/Downloads/Scendar/L2.xlsx
```

### CSV Preview

```bash
python scripts/load_fin_pandl.py --csv-out /tmp/preview.csv ~/Downloads/Scendar/GSP.xlsx
```

---

## Entity / Gym Reference

| Entity | Gym Label | Location |
|--------|-----------|----------|
| Global Strength Projects Pty Ltd | `bridge` | Bridge St |
| Lockeroom Two Pty Ltd | `bligh` | Bligh St |
| Lockeroom Three Pty Ltd | `collins` | Collins St |

---

## Derived Fields (Automatic)

The P&L loader automatically derives these fields:

- **`payroll_type`**: Set to Coaches / Executives / Casuals when the category contains "Wages" or "Salaries" and a matching keyword.
- **`recharge_to_gym`**: Set to `bligh` when gym is `bridge`, the transaction is a credit, and "Recharge" appears in the category or description.

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `Cannot detect entity from row 2` | The Excel file doesn't contain a recognised entity name in row 2. Check the file is a Scendar Account Transactions export. |
| `Install supabase: pip install supabase` | Run `pip install -r requirements.txt` in your virtual environment. |
| `Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY` | Export the env vars or create a `.env` file. Use `--dry-run` or `--csv-out` to test without Supabase. |
| Duplicate data inserted | Always run the dedup check SQL before importing. If duplicates exist, delete them first: `DELETE FROM fin_pandl WHERE date >= '...' AND date < '...'` |

---

## Using the Cursor Skill (Any Device)

The repo includes a Cursor Skill that automates the entire import workflow -- just say "import payroll" or "import account transactions" and the agent handles detection, dedup checks, and script execution.

**The skill is bundled in the repo** at `.cursor/skills/monthly-import/SKILL.md` and activates automatically when the repo is your open workspace.

**To use it from any workspace on any device**, install it as a personal skill:

```bash
# Clone the repo (if not already done)
git clone https://github.com/towshau/helm_p-l.git ~/helm_p-l

# Install the skill as a personal Cursor skill
mkdir -p ~/.cursor/skills/monthly-import
cp ~/helm_p-l/.cursor/skills/monthly-import/SKILL.md ~/.cursor/skills/monthly-import/SKILL.md
```

After this, the agent will recognise payroll/accounting uploads in any Cursor workspace on that machine. The skill tells the agent to clone/pull the repo automatically if needed.

---

## File Structure

```
helm_p-l/
├── README.md                          # This file -- SOP
├── requirements.txt                   # Python dependencies
├── .cursor/skills/monthly-import/
│   └── SKILL.md                       # Cursor AI skill for automated imports
├── scripts/
│   ├── load_payroll_hrs.py            # Payroll CSV → fin_payroll_hrs
│   └── load_fin_pandl.py             # Account Transactions → fin_pandl (Excel + CSV)
└── backfill_fin_pandl.py              # Original full-history backfill (reference)
```
