# Cost of Sales (COS) – Calculation Plan

## Purpose

Define how to calculate **Cost of Sales** for the Lockeroom P&L using `public.fin_pandl`, so it aligns with your chart of accounts and stays consistent with how you treat recharges and date ranges elsewhere (e.g. Advertising, payroll).

---

## Accounting context

**Cost of Sales** (or Cost of Goods/Services Sold) is the direct cost of delivering the revenue you’ve recognised. For a gym business it usually includes:

- Direct cost of products sold (e.g. supplements, apparel) and related expenses (e.g. shipping, discounts).
- Direct cost of services that generate “other” revenue (e.g. nutrition coaching, medicals, boxing, dexas, laundry, vending).
- Payment-processing costs that are a direct cost of making sales (e.g. Stripe/merchant fees).
- Contractor / casual labour that is directly tied to delivering those services (if you treat it as COS rather than payroll).

Recharges (credits that allocate cost to another entity) should **not** increase COS; they reduce net cost. So the same approach as Advertising and payroll works: **SUM(debit) − SUM(credit)** for the chosen categories and filters.

---

## Credits: sales vs recharges

In COS-related categories, **credits** can be:

| Type    | Meaning                    | Example                                      |
|---------|----------------------------|----------------------------------------------|
| **Sales**   | Revenue / refunds in that account | Supplement sales, nutrition revenue, returns. |
| **Recharges** | Cost allocated to another gym     | “Gym Other - X Recharge”, or description contains “Recharge”. |

**How we handle them**

- **Current formula** `SUM(debit) − SUM(credit)` subtracts **all** credits (sales and recharges). So:
  - Sales credits correctly reduce COS (net cost after revenue).
  - Recharge credits also reduce the **payer’s** COS (the amount recharged out is no longer on their P&L). So recharges are already handled correctly in the total.
- **Identifying recharges:** Use `recharge_to_gym IS NOT NULL` (we tag those in the loader when it’s a credit and “Recharge” appears in category or description), or match by name: `category ILIKE '%Recharge%'` or `description ILIKE '%Recharge%'`.

**If you want to treat recharges differently**

- **Option 1 – Keep as-is (recommended):** Net COS = `SUM(debit) − SUM(credit)`. Recharges stay in the credits; total is correct for the paying entity.
- **Option 2 – Exclude recharge credits from the subtraction:** Only subtract “sales” credits, so recharges don’t reduce the number. Then COS = `SUM(debit) − SUM(credit)` where `recharge_to_gym IS NULL` (and only credit rows; debit rows stay as-is). That gives “COS before recharges” (gross cost minus sales only). You’d need to apply the “no recharge” filter only to the credit side (e.g. `SUM(debit) - SUM(CASE WHEN recharge_to_gym IS NULL THEN credit ELSE 0 END)`), or exclude recharge rows entirely (then you’re not subtracting those credits at all).
- **Option 3 – Report recharges separately:** Keep total COS as Option 1, and add a separate metric “Recharged out (COS)” = `SUM(credit)` where `recharge_to_gym IS NOT NULL` and category is in your COS list.

The example queries below use **Option 1** (all credits reduce COS; recharges are included in that subtraction). If you choose Option 2 or 3, the plan can be updated with the exact SQL.

---

## Your data: categories that relate to COS

From the imported Scendar data in `fin_pandl`, these categories are COS‑related:

### 1. Explicit Cost of Sales

| Category                     | Notes                                      |
|-----------------------------|--------------------------------------------|
| Cost of Sales - Gym Other   | Direct “gym other” cost line in your P&L.  |

### 2. Gym Other (direct cost of “gym other” revenue)

In these accounts, **debits** = cost/expense (e.g. cost of goods, direct cost of delivering the service). **Credits** = sales/revenue or refunds (e.g. income from selling supplements, or a return). So the same category can have both: debits for cost, credits for sales. Using **SUM(debit) − SUM(credit)** gives the **net** for each: positive = net cost (included in COS), negative = net revenue (reduces total COS).

| Category                       | Debits = cost side                            | Credits = sales / contra                       |
|--------------------------------|-----------------------------------------------|-----------------------------------------------|
| Gym Other                      | General gym‑other cost                        | Gym‑other revenue / refunds                   |
| Gym Other - Apparel sales      | Cost of apparel (purchase, etc.)              | Apparel sales / returns                        |
| Gym Other - Boxing             | Direct cost of boxing                         | Boxing revenue                                 |
| Gym Other - Dexa Scans         | Direct cost of dexas                          | Dexa revenue                                  |
| Gym Other - Discounted Supplements | Cost of discounted supplements           | Sales / contra                                |
| Gym Other - Laundry            | Cost of laundry                               | Laundry revenue                               |
| Gym Other - Medicals           | Direct cost of medicals                       | Medicals revenue                               |
| Gym Other - Nutrition Coaching | Direct cost of nutrition delivery             | Nutrition coaching revenue                     |
| Gym Other - Product Sales     | Cost of products                              | Product sales / returns                        |
| Gym Other - Running            | Direct cost of running                        | Running revenue                                |
| Gym Other - Socials            | Direct cost tied to socials                   | Socials revenue                                |
| Gym Other - Supplements        | Cost of supplements                           | Supplement sales / returns                     |
| Gym Other - Upgrade            | Cost tied to upgrades                         | Upgrade revenue                                |
| Gym Other - Vending Machine    | Cost of vending (stock, etc.)                 | Vending revenue                                |

So yes: the “cost” column above refers to **debits**; **credits** in those same categories represent sales (or refunds). The formula **SUM(debit) − SUM(credit)** gives net cost of sales for the period (positive = net cost, negative = net revenue from that line).

### 3. Contractors (if treated as COS)

| Category                | Notes                                      |
|-------------------------|--------------------------------------------|
| Contractors             | Contractor cost; recharge rows are credits. |
| Contractors - Coaches   | Coach contractor cost.                    |
| Contractor - Coach Recharge / Contractors Recharge | Credits; net off in SUM(debit)−SUM(credit). |

### 4. Payment processing (direct cost of sales)

| Category              | Notes                                           |
|-----------------------|-------------------------------------------------|
| Merchant Fee          | Direct cost of taking payment.                  |
| Stripe Fees           | Same.                                           |
| Stripe Fees (no GST)  | Same.                                           |
| Stripe Fees Recharged / Reimbursed | Credits; net off in SUM(debit)−SUM(credit). |

---

## Recommended calculation

- **Formula:** `COS = SUM(debit) − SUM(credit)` for the selected categories and filters.
- **Date range:** Same as rest of dashboard: `date >= {{ dateRangePicker1.value.start }}::date` and `date <= {{ dateRangePicker1.value.end }}::date`.
- **Recharges:** Credits include both sales and recharges; both are subtracted in `SUM(debit) − SUM(credit)`, so the payer’s COS is correct. Recharge rows are identified by `recharge_to_gym IS NOT NULL` or “Recharge” in category/description (see “Credits: sales vs recharges” above). No extra filter needed for the total.
- **Gym:** Optional. If you want COS by location, add the same case‑insensitive gym filter used elsewhere.

### Option A – Narrow COS (only explicit + Gym Other detail)

Use only categories that are clearly direct cost of “gym other” and the explicit COS line:

- `Cost of Sales - Gym Other`
- `Gym Other` (and optionally only the subcategories `Gym Other - %` if you prefer to exclude a generic “Gym Other” line)
- Optionally: `Merchant Fee`, `Stripe Fees`, `Stripe Fees (no GST)` (as direct cost of sales).

### Option B – Broader COS (include contractors and Stripe)

Same as Option A, plus:

- `Contractors`, `Contractors - Coaches`
- `Merchant Fee`, `Stripe Fees`, `Stripe Fees (no GST)`

Recharge categories (e.g. Contractor - Coach Recharge, Contractors Recharge, Stripe Fees Recharged/Reimbursed) are still included in the same query; the formula nets them out via credits.

---

## Example queries

### 1. Narrow COS (no gym filter)

Categories: Cost of Sales - Gym Other + all “Gym Other” and “Gym Other - %” + Stripe/Merchant fees.

```sql
SELECT COALESCE(SUM(debit), 0) - COALESCE(SUM(credit), 0) AS cost_of_sales
FROM public.fin_pandl
WHERE date >= {{ dateRangePicker1.value.start }}::date
  AND date <= {{ dateRangePicker1.value.end }}::date
  AND (
    category ILIKE 'Cost of Sales - Gym Other'
    OR category ILIKE 'Gym Other'
    OR category ILIKE 'Gym Other - %'
    OR category IN ('Merchant Fee', 'Stripe Fees', 'Stripe Fees (no GST)')
  );
```

Note: `ILIKE 'Gym Other - %'` matches any category starting with “Gym Other - ” (e.g. “Gym Other - Supplements”). In Postgres this is valid.

### 2. Broader COS (include contractors; no gym filter)

Add Contractors and Contractors - Coaches:

```sql
SELECT COALESCE(SUM(debit), 0) - COALESCE(SUM(credit), 0) AS cost_of_sales
FROM public.fin_pandl
WHERE date >= {{ dateRangePicker1.value.start }}::date
  AND date <= {{ dateRangePicker1.value.end }}::date
  AND (
    category ILIKE 'Cost of Sales - Gym Other'
    OR category ILIKE 'Gym Other'
    OR category ILIKE 'Gym Other - %'
    OR category IN ('Merchant Fee', 'Stripe Fees', 'Stripe Fees (no GST)')
    OR category ILIKE 'Contractors%'
  );
```

### 3. With gym filter (case‑insensitive)

Same logic as your other metrics; add:

```sql
  AND (
    {{ !gymLocationFilter.value || gymLocationFilter.value === '' }}
    OR LOWER(gym) = LOWER({{ gymLocationFilter.value }})
  )
```

---

## Decisions for you to confirm

1. **Contractors:** Do you want Contractors / Contractors - Coaches in COS (Option B) or only in payroll / a separate line (Option A)?
2. **Stripe / Merchant fees:** Include in COS (recommended as direct cost of sales) or show as a separate “Payment processing” line?
3. **Gym Other alone:** Include the generic “Gym Other” category in COS, or only “Cost of Sales - Gym Other” and the “Gym Other - X” subcategories?
4. **Gym filter:** Do you need COS by location (gym) on the dashboard, or only group-wide for the date range?

Once you confirm these, the final query can be fixed to match (and copied into Retool).

---

## Summary

| Item              | Recommendation |
|-------------------|----------------|
| Formula           | `SUM(debit) − SUM(credit)` (recharges net out automatically). |
| Date filter       | Same as rest of dashboard (date range picker). |
| Gym filter        | Optional; use same case‑insensitive pattern as other queries if needed. |
| Categories        | At least: Cost of Sales - Gym Other, Gym Other, Gym Other - %. Optionally: Contractors%, Merchant Fee, Stripe Fees. |
| Recharges          | No extra filter; credits already reduce the total. |
